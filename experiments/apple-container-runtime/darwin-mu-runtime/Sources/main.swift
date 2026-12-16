// Darwin/µ Apple Container runtime plugin (experimental).
//
// Implements the container runtime XPC service contract using the
// Virtualization.framework guest harness (vzprobe) and the serial guest
// console. The plugin is intentionally launched under a private plugin
// directory; it never modifies the installed Apple Container runtime.

import Foundation
import XPC

let routeKey = "com.apple.container.xpc.route"
let errorKey = "com.apple.container.xpc.error"
let ansiRegex = try! NSRegularExpression(pattern: "\u{001B}(?:\\[[0-?]*[ -/]*[@-~]|\\][^\u{0007}]*(?:\u{0007}|\u{001B}\\\\)|[@-Z\\\\-_])")
let argumentParserLock = NSLock()

func log(_ message: String) {
    FileHandle.standardError.write(("darwin-mu-runtime: \(message)\n").data(using: .utf8)!)
}

enum PluginError: Error {
    case invalid(String)
    case state(String)
    case unsupported(String)

    var code: String {
        switch self {
        case .invalid: return "invalidArgument"
        case .state: return "invalidState"
        case .unsupported: return "unsupported"
        }
    }

    var message: String {
        switch self {
        case .invalid(let m), .state(let m), .unsupported(let m): return m
        }
    }
}

func dictionaryData(_ object: xpc_object_t, _ key: String) -> Data? {
    var length = 0
    guard let bytes = xpc_dictionary_get_data(object, key, &length), length > 0 else { return nil }
    return Data(bytes: bytes, count: length)
}

func setDictionaryData(_ object: xpc_object_t, _ key: String, _ data: Data) {
    data.withUnsafeBytes { raw in
        if let base = raw.baseAddress {
            xpc_dictionary_set_data(object, key, base, data.count)
        }
    }
}

func setReplyError(_ reply: xpc_object_t, _ error: Error) {
    let code: String
    let message: String
    if let e = error as? PluginError {
        code = e.code
        message = e.message
    } else {
        code = "internalError"
        message = String(describing: error)
    }
    let payload = try? JSONSerialization.data(withJSONObject: ["code": code, "message": message])
    if let payload { setDictionaryData(reply, errorKey, payload) }
}

func stringArg(_ object: xpc_object_t, _ key: String) -> String? {
    guard let c = xpc_dictionary_get_string(object, key) else { return nil }
    return String(cString: c)
}

func sendReply(_ connection: xpc_connection_t, _ message: xpc_object_t, _ body: (xpc_object_t) throws -> Void) {
    guard let reply = xpc_dictionary_create_reply(message) else { return }
    do {
        try body(reply)
    } catch {
        setReplyError(reply, error)
    }
    xpc_connection_send_message(connection, reply)
}

func stripANSI(_ data: Data) -> String {
    let text = String(decoding: data, as: UTF8.self)
        .replacingOccurrences(of: "\r\n", with: "\n")
        .replacingOccurrences(of: "\r", with: "")
    let ns = text as NSString
    return ansiRegex.stringByReplacingMatches(in: text, range: NSRange(location: 0, length: ns.length), withTemplate: "")
}

func shellQuote(_ value: String) -> String {
    if value.isEmpty { return "''" }
    if value.range(of: "^[A-Za-z0-9_@%+=:,./-]+$", options: .regularExpression) != nil {
        return value
    }
    return "'" + value.replacingOccurrences(of: "'", with: "'\\''") + "'"
}

func writeAll(fd: Int32, data: Data) {
    var offset = 0
    data.withUnsafeBytes { raw in
        guard let base = raw.baseAddress else { return }
        while offset < data.count {
            let n = write(fd, base.advanced(by: offset), data.count - offset)
            if n <= 0 { break }
            offset += n
        }
    }
}

final class SerialGuest {
    private let process = Process()
    private let stdinPipe = Pipe()
    private let stdoutPipe = Pipe()
    private let stderrPipe = Pipe()
    private let lock = NSLock()
    private var buffer = Data()
    private var promptSeen = false
    private var exited = false
    private var tempDir: URL?

    init(image: URL, vzprobe: URL, bootTimeout: Double = 20) throws {
        guard FileManager.default.fileExists(atPath: image.path) else {
            throw PluginError.state("guest image does not exist: \(image.path)")
        }
        guard FileManager.default.fileExists(atPath: vzprobe.path) else {
            throw PluginError.state("vzprobe harness does not exist: \(vzprobe.path)")
        }
        let temp = FileManager.default.temporaryDirectory
            .appendingPathComponent("darwin-mu-runtime-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: temp, withIntermediateDirectories: true)
        tempDir = temp
        process.executableURL = vzprobe
        process.arguments = [image.path, temp.appendingPathComponent("vars.bin").path, "3600"]
        process.standardInput = stdinPipe
        process.standardOutput = stdoutPipe
        process.standardError = stderrPipe
        stdoutPipe.fileHandleForReading.readabilityHandler = { [weak self] handle in
            let data = handle.availableData
            if data.isEmpty { return }
            self?.lock.lock()
            self?.buffer.append(data)
            self?.lock.unlock()
        }
        stderrPipe.fileHandleForReading.readabilityHandler = { handle in
            let data = handle.availableData
            if !data.isEmpty {
                log("vzprobe: " + String(decoding: data, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines))
            }
        }
        try process.run()
        guard let prompt = waitFor("darwin# ", timeout: bootTimeout) else {
            let tail = snapshotText()
            stop()
            throw PluginError.state("guest did not reach shell prompt: \(tail.suffix(400))")
        }
        _ = prompt
    }

    func snapshotText() -> String {
        lock.lock()
        let data = buffer
        lock.unlock()
        return stripANSI(data)
    }

    private func waitFor(_ needle: String, timeout: Double) -> String? {
        let deadline = Date().addingTimeInterval(timeout)
        while Date() < deadline {
            lock.lock()
            let text = String(decoding: buffer, as: UTF8.self)
            if let range = text.range(of: needle) {
                let prefix = String(text[..<range.upperBound])
                let rest = String(text[range.upperBound...])
                buffer = Data(rest.utf8)
                lock.unlock()
                return prefix
            }
            lock.unlock()
            if !process.isRunning { return nil }
            usleep(20_000)
        }
        return nil
    }

    func run(_ command: String, timeout: Double = 30) throws -> (Int32, String) {
        let nonce = String(UUID().uuidString.replacingOccurrences(of: "-", with: "").prefix(8)).lowercased()
        let begin = "__MU_BEGIN_\(nonce)"
        let marker = "__MU_RC_\(nonce)"
        let payload = "printf '\\n__MU_BEGIN_%s\\n' '\(nonce)'; \(command); __mu_rc=$?; " +
            "printf '\\n__MU_RC_%s=%d\\n' '\(nonce)' \"$__mu_rc\"\r"
        guard payload.utf8.count <= 180 else {
            throw PluginError.invalid("command is too long for the serial RX envelope (\(payload.utf8.count) > 180)")
        }
        guard process.isRunning else { throw PluginError.state("guest harness is not running") }
        stdinPipe.fileHandleForWriting.write(Data(payload.utf8))
        let deadline = Date().addingTimeInterval(timeout)
        var output = ""
        while Date() < deadline {
            lock.lock()
            let text = String(decoding: buffer, as: UTF8.self)
            let beginRange = text.range(of: begin + "\r\r\n") ?? text.range(of: begin + "\n")
            let endRange = text.range(of: marker + "=")
            if let b = beginRange, let e = endRange, b.upperBound <= e.lowerBound {
                let tailText = String(text[b.upperBound..<e.lowerBound])
                let tail = String(text[e.lowerBound...])
                let label = marker + "="
                if let r = tail.range(of: label) {
                    let after = tail[r.upperBound...]
                    let digits = after.prefix { $0.isNumber }
                    if !digits.isEmpty {
                        let rest = String(after[after.index(after.startIndex, offsetBy: digits.count)...])
                        output = stripANSI(Data(tailText.utf8))
                            .trimmingCharacters(in: CharacterSet.newlines)
                        buffer = Data(rest.utf8)
                        lock.unlock()
                        return (Int32(digits) ?? 1, output)
                    }
                }
            }
            lock.unlock()
            if !process.isRunning { throw PluginError.state("guest exited before command completion") }
            usleep(20_000)
        }
        throw PluginError.state("timeout waiting for guest command")
    }

    func stop() {
        stdoutPipe.fileHandleForReading.readabilityHandler = nil
        stderrPipe.fileHandleForReading.readabilityHandler = nil
        if process.isRunning {
            process.terminate()
            let deadline = Date().addingTimeInterval(3)
            while process.isRunning && Date() < deadline { usleep(20_000) }
            if process.isRunning { kill(process.processIdentifier, SIGKILL) }
        }
        if let temp = tempDir {
            try? FileManager.default.removeItem(at: temp)
            tempDir = nil
        }
    }

    deinit { stop() }
}

struct ProcessSpec {
    let executable: String
    let arguments: [String]
    let environment: [String]
    let workingDirectory: String
}

struct ProcessRecord {
    let spec: ProcessSpec
    let stdoutFD: Int32?
    let stderrFD: Int32?
    var exitCode: Int32?
    var exitedAt: Date?
}

final class RuntimeState {
    let root: URL
    let uuid: String
    let image: URL
    let vzprobe: URL
    let lock = NSLock()
    var guest: SerialGuest?
    var booted = false
    var started = false
    var processes: [String: ProcessRecord] = [:]
    var containerConfig: Any?
    var containerOptions: Any?
    var startedAt: Date?
    var bootstrapStdoutFD: Int32?
    var bootstrapStderrFD: Int32?

    init(root: URL, uuid: String, resources: URL?, repoRoot: URL) {
        self.root = root
        self.uuid = uuid
        let env = ProcessInfo.processInfo.environment
        if let custom = env["DARWIN_MU_IMAGE"], !custom.isEmpty {
            self.image = URL(fileURLWithPath: custom)
        } else {
            self.image = repoRoot.appendingPathComponent("build/darwin-mu-vz.img")
        }
        if let custom = env["DARWIN_MU_VZPROBE"], !custom.isEmpty {
            self.vzprobe = URL(fileURLWithPath: custom)
        } else {
            self.vzprobe = repoRoot.appendingPathComponent("host/vzprobe/vzprobe")
        }
        if let c = [
            root.appendingPathComponent("runtime-configuration.json"),
            root.appendingPathComponent("config.json"),
        ].compactMap({ try? Data(contentsOf: $0) }).first,
           let obj = try? JSONSerialization.jsonObject(with: c) as? [String: Any] {
            if let config = obj["containerConfiguration"] as? [String: Any] {
                containerConfig = config
                containerOptions = obj["options"]
            } else if obj["initProcess"] is [String: Any] {
                containerConfig = obj
            }
        }
    }

    func writeBundleFiles() {
        if let config = containerConfig,
           let data = try? JSONSerialization.data(withJSONObject: config) {
            try? data.write(to: root.appendingPathComponent("config.json"))
        }
        if let options = containerOptions,
           let data = try? JSONSerialization.data(withJSONObject: options) {
            try? data.write(to: root.appendingPathComponent("options.json"))
        }
    }

    func loadInitSpec() throws -> ProcessSpec {
        guard let obj = containerConfig as? [String: Any],
              let ip = obj["initProcess"] as? [String: Any],
              let exe = ip["executable"] as? String else {
            throw PluginError.state("bundle config.json has no initProcess")
        }
        return ProcessSpec(
            executable: exe,
            arguments: ip["arguments"] as? [String] ?? [],
            environment: ip["environment"] as? [String] ?? [],
            workingDirectory: ip["workingDirectory"] as? String ?? "/"
        )
    }

    func specFromJSON(_ data: Data) throws -> ProcessSpec {
        guard let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any],
              let exe = obj["executable"] as? String else {
            throw PluginError.invalid("invalid process configuration")
        }
        return ProcessSpec(
            executable: exe,
            arguments: obj["arguments"] as? [String] ?? [],
            environment: obj["environment"] as? [String] ?? [],
            workingDirectory: obj["workingDirectory"] as? String ?? "/"
        )
    }

    func startProcess(id: String) throws {
        let spec: ProcessSpec
        let stdoutFD: Int32?
        let stderrFD: Int32?
        lock.lock()
        if var existing = processes[id] {
            if existing.exitCode == nil {
                lock.unlock()
                return
            }
            spec = existing.spec
            stdoutFD = existing.stdoutFD
            stderrFD = existing.stderrFD
            existing.exitCode = nil
            existing.exitedAt = nil
            processes[id] = existing
        } else if id == uuid {
            lock.unlock()
            spec = try loadInitSpec()
            lock.lock()
            stdoutFD = bootstrapStdoutFD
            stderrFD = bootstrapStderrFD
            bootstrapStdoutFD = nil
            bootstrapStderrFD = nil
            processes[id] = ProcessRecord(spec: spec, stdoutFD: stdoutFD, stderrFD: stderrFD, exitCode: nil, exitedAt: nil)
        } else {
            lock.unlock()
            throw PluginError.state("unknown process id \(id)")
        }
        guard let guest = guest else {
            lock.unlock()
            throw PluginError.state("sandbox is not booted")
        }
        if id == uuid { started = true }
        lock.unlock()
        DispatchQueue.global(qos: .userInitiated).async {
            var command = ""
            if !spec.workingDirectory.isEmpty && spec.workingDirectory != "/" {
                command += "cd \(shellQuote(spec.workingDirectory)) && "
            }
            command += ([spec.executable] + spec.arguments).map(shellQuote).joined(separator: " ")
            let result: (Int32, String)
            do {
                result = try guest.run(command, timeout: 120)
            } catch {
                let message = "darwin-mu-runtime: \(error)\n"
                if let fd = stderrFD { writeAll(fd: fd, data: Data(message.utf8)) }
                result = (125, message)
            }
            let (rc, output) = result
            if let fd = stdoutFD, !output.isEmpty {
                writeAll(fd: fd, data: Data((output + "\n").utf8))
            } else if let fd = stderrFD, !output.isEmpty {
                writeAll(fd: fd, data: Data((output + "\n").utf8))
            }
            self.lock.lock()
            if var rec = self.processes[id] {
                rec.exitCode = rc
                rec.exitedAt = Date()
                self.processes[id] = rec
            }
            self.lock.unlock()
        }
    }

    func waitProcess(id: String, timeout: Double = 120) throws -> (Int32, Date) {
        let deadline = Date().addingTimeInterval(timeout)
        while Date() < deadline {
            lock.lock()
            if let rec = processes[id], let rc = rec.exitCode, let at = rec.exitedAt {
                lock.unlock()
                return (rc, at)
            }
            let running = guest?.processIsRunning ?? false
            lock.unlock()
            if !running { throw PluginError.state("guest stopped while waiting for process \(id)") }
            usleep(20_000)
        }
        throw PluginError.state("timed out waiting for process \(id)")
    }

    func snapshotJSON() -> Data {
        lock.lock()
        let status = (booted && started) ? "running" : "stopped"
        let cfg = containerConfig
        lock.unlock()
        var containerList: [[String: Any]] = []
        if let cfg = cfg as? [String: Any] {
            containerList.append([
                "configuration": cfg,
                "status": status,
                "networks": [],
            ])
        }
        let obj: [String: Any] = [
            "status": status,
            "networks": [],
            "containers": containerList,
        ]
        return (try? JSONSerialization.data(withJSONObject: obj)) ?? Data("{\"status\":\"stopped\",\"networks\":[],\"containers\":[]}".utf8)
    }

    func stop() {
        lock.lock()
        guest?.stop()
        guest = nil
        booted = false
        started = false
        for (id, var rec) in processes where rec.exitCode == nil {
            rec.exitCode = 143
            rec.exitedAt = Date()
            processes[id] = rec
        }
        for rec in processes.values {
            if let fd = rec.stdoutFD { close(fd) }
            if let fd = rec.stderrFD { close(fd) }
        }
        if let fd = bootstrapStdoutFD { close(fd); bootstrapStdoutFD = nil }
        if let fd = bootstrapStderrFD { close(fd); bootstrapStderrFD = nil }
        lock.unlock()
    }
}

extension SerialGuest {
    var processIsRunning: Bool { process.isRunning }
}

func parseArguments() -> (root: URL, uuid: String, resources: URL?, debug: Bool)? {
    let args = Array(CommandLine.arguments.dropFirst())
    guard args.first == "start" || args.first == "selftest-routes" else { return nil }
    var root: String?
    var uuid: String?
    var resources: String?
    var i = 1
    while i < args.count {
        switch args[i] {
        case "--root":
            i += 1; if i < args.count { root = args[i] }
        case "--uuid":
            i += 1; if i < args.count { uuid = args[i] }
        case "--resources":
            i += 1; if i < args.count { resources = args[i] }
        case "--debug":
            break
        default:
            break
        }
        i += 1
    }
    guard let root, let uuid else { return nil }
    return (URL(fileURLWithPath: root), uuid, resources.map { URL(fileURLWithPath: $0) }, args.contains("--debug"))
}

if CommandLine.arguments.dropFirst().first == "selftest" {
    let args = Array(CommandLine.arguments.dropFirst(2))
    var imagePath: String?
    var vzPath: String?
    var command = "/bin/uname -a"
    var i = 0
    while i < args.count {
        switch args[i] {
        case "--image": i += 1; if i < args.count { imagePath = args[i] }
        case "--vzprobe": i += 1; if i < args.count { vzPath = args[i] }
        case "--command": i += 1; if i < args.count { command = args[i] }
        default: break
        }
        i += 1
    }
    let bin = URL(fileURLWithPath: CommandLine.arguments[0]).resolvingSymlinksInPath()
    let root = bin.deletingLastPathComponent().deletingLastPathComponent()
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
    let image = URL(fileURLWithPath: imagePath ?? root.appendingPathComponent("build/darwin-mu-vz.img").path)
    let vz = URL(fileURLWithPath: vzPath ?? root.appendingPathComponent("host/vzprobe/vzprobe").path)
    do {
        let guest = try SerialGuest(image: image, vzprobe: vz)
        let (rc, output) = try guest.run(command, timeout: 30)
        print(output)
        print("PLUGIN_SELFTEST_RC=\(rc)")
        guest.stop()
        exit(rc == 0 ? 0 : 1)
    } catch {
        log("selftest failed: \(error)")
        exit(1)
    }
}

let parsedOrNil = parseArguments()
guard let parsed = parsedOrNil else {
    FileHandle.standardError.write(Data("usage: darwin-mu-runtime start --root PATH --uuid ID [--resources PATH] [--debug]\n".utf8))
    exit(2)
}

let executableURL = URL(fileURLWithPath: CommandLine.arguments[0]).resolvingSymlinksInPath()
let repoRoot = executableURL
    .deletingLastPathComponent() // bin
    .deletingLastPathComponent() // darwin-mu-runtime
    .deletingLastPathComponent() // apple-container-runtime
    .deletingLastPathComponent() // experiments
    .deletingLastPathComponent() // repo root
let state = RuntimeState(root: parsed.root, uuid: parsed.uuid, resources: parsed.resources, repoRoot: repoRoot)
let label = "com.apple.container.runtime.darwin-mu-runtime.\(parsed.uuid)"
log("starting \(label), root=\(parsed.root.path)")

var mainConnection: xpc_connection_t?

func handleRoute(_ route: String, _ message: xpc_object_t, _ reply: xpc_object_t) throws {
    switch route {
    case "com.apple.container.runtime/createEndpoint":
        guard let conn = mainConnection else { throw PluginError.state("endpoint connection unavailable") }
        xpc_dictionary_set_value(reply, "runtimeServiceEndpoint", xpc_endpoint_create(conn))
    case "com.apple.container.runtime/bootstrap":
        if let v = xpc_dictionary_get_value(message, "stdout") {
            state.lock.lock()
            state.bootstrapStdoutFD = xpc_fd_dup(v)
            state.lock.unlock()
        }
        if let v = xpc_dictionary_get_value(message, "stderr") {
            state.lock.lock()
            state.bootstrapStderrFD = xpc_fd_dup(v)
            state.lock.unlock()
        }
        state.lock.lock()
        if state.guest == nil {
            let guest = try SerialGuest(image: state.image, vzprobe: state.vzprobe)
            state.guest = guest
            state.booted = true
            state.startedAt = Date()
        }
        state.lock.unlock()
        state.writeBundleFiles()
    case "com.apple.container.runtime/state":
        setDictionaryData(reply, "snapshot", state.snapshotJSON())
    case "com.apple.container.runtime/statistics":
        let stats: [String: Any] = ["id": state.uuid, "numProcesses": 1]
        setDictionaryData(reply, "statistics", try JSONSerialization.data(withJSONObject: stats))
    case "com.apple.container.runtime/createProcess":
        guard let id = stringArg(message, "id"),
              let configData = dictionaryData(message, "processConfig") else {
            throw PluginError.invalid("missing id or processConfig")
        }
        let spec = try state.specFromJSON(configData)
        var outFD: Int32?
        var errFD: Int32?
        if let v = xpc_dictionary_get_value(message, "stdout") { outFD = xpc_fd_dup(v) }
        if let v = xpc_dictionary_get_value(message, "stderr") { errFD = xpc_fd_dup(v) }
        state.lock.lock()
        state.processes[id] = ProcessRecord(spec: spec, stdoutFD: outFD, stderrFD: errFD, exitCode: nil, exitedAt: nil)
        state.lock.unlock()
    case "com.apple.container.runtime/start":
        guard let id = stringArg(message, "id") else { throw PluginError.invalid("missing id") }
        try state.startProcess(id: id)
    case "com.apple.container.runtime/wait":
        guard let id = stringArg(message, "id") else { throw PluginError.invalid("missing id") }
        let (rc, at) = try state.waitProcess(id: id)
        xpc_dictionary_set_int64(reply, "exitCode", Int64(rc))
        xpc_dictionary_set_date(reply, "exitedAt", Int64(at.timeIntervalSince1970 * 1_000_000_000))
    case "com.apple.container.runtime/kill":
        guard let id = stringArg(message, "id") else { throw PluginError.invalid("missing id") }
        state.lock.lock()
        if var rec = state.processes[id], rec.exitCode == nil {
            rec.exitCode = 137
            rec.exitedAt = Date()
            state.processes[id] = rec
        }
        state.lock.unlock()
        if id == state.uuid {
            DispatchQueue.global().asyncAfter(deadline: .now() + 0.2) { state.stop() }
        }
    case "com.apple.container.runtime/resize":
        break
    case "com.apple.container.runtime/stop":
        state.stop()
    case "com.apple.container.runtime/shutdown":
        state.stop()
        DispatchQueue.global().asyncAfter(deadline: .now() + 2.0) { exit(0) }
        // Give concurrent wait replies time to reach the CLI before launchd
        // deregisters this helper job.
        Thread.sleep(forTimeInterval: 0.75)
    case "com.apple.container.runtime/clean":
        break
    case "com.apple.container.runtime/dial":
        throw PluginError.unsupported("vsock dial is not implemented in the Darwin/mu 0.1.0 serial runtime")
    case "com.apple.container.runtime/copyIn", "com.apple.container.runtime/copyOut":
        throw PluginError.unsupported("file copy is not implemented in the Darwin/mu 0.1.0 serial runtime")
    case "com.apple.container.runtime/snapshotDisk":
        throw PluginError.unsupported("disk snapshot is not implemented in the Darwin/mu 0.1.0 serial runtime")
    default:
        throw PluginError.invalid("unknown runtime route \(route)")
    }
}

if CommandLine.arguments.dropFirst().first == "selftest-routes" {
    func callRoute(_ route: String, _ configure: (xpc_object_t) -> Void = { _ in }) throws -> xpc_object_t {
        let msg = xpc_dictionary_create_empty()
        let reply = xpc_dictionary_create_empty()
        configure(msg)
        try handleRoute(route, msg, reply)
        return reply
    }
    do {
        _ = try callRoute("com.apple.container.runtime/bootstrap")
        _ = try callRoute("com.apple.container.runtime/state")
        _ = try callRoute("com.apple.container.runtime/start") { xpc_dictionary_set_string($0, "id", state.uuid) }
        let waitReply = try callRoute("com.apple.container.runtime/wait") {
            xpc_dictionary_set_string($0, "id", state.uuid)
        }
        let rc = xpc_dictionary_get_int64(waitReply, "exitCode")
        let stateReply = try callRoute("com.apple.container.runtime/state")
        if let data = dictionaryData(stateReply, "snapshot"),
           let text = String(data: data, encoding: .utf8) {
            print("state=\(text)")
            if !text.contains("running") || !text.contains(state.uuid) {
                throw PluginError.state("invalid state snapshot: \(text)")
            }
        } else {
            throw PluginError.state("missing state snapshot")
        }
        _ = try callRoute("com.apple.container.runtime/stop")
        print("PLUGIN_ROUTES_RC=\(rc)")
        exit(rc == 0 ? 0 : 1)
    } catch {
        log("selftest-routes failed: \(error)")
        exit(1)
    }
}

func serveConnection(_ conn: xpc_connection_t) {
    xpc_connection_set_event_handler(conn, { msg in
        if xpc_get_type(msg) == XPC_TYPE_DICTIONARY {
            guard let route = stringArg(msg, routeKey) else { return }
            DispatchQueue.global().async {
                sendReply(conn, msg) { reply in
                    try handleRoute(route, msg, reply)
                }
            }
        }
    })
    xpc_connection_activate(conn)
}

let mainConn = xpc_connection_create(nil, nil)
mainConnection = mainConn
xpc_connection_set_event_handler(mainConn, { object in
    let type = xpc_get_type(object)
    if type == XPC_TYPE_CONNECTION {
        serveConnection(object)
    } else if type == XPC_TYPE_ERROR {
        // Keep the service alive until launchd job ends.
    }
})
xpc_connection_activate(mainConn)

let listener = xpc_connection_create_mach_service(label, nil, UInt64(XPC_CONNECTION_MACH_SERVICE_LISTENER))
xpc_connection_set_event_handler(listener, { object in
    let type = xpc_get_type(object)
    if type == XPC_TYPE_CONNECTION {
        serveConnection(object)
    } else if type == XPC_TYPE_ERROR {
        log("listener error: \(String(describing: xpc_dictionary_get_string(object, XPC_ERROR_KEY_DESCRIPTION)))")
    }
})
xpc_connection_activate(listener)
dispatchMain()
