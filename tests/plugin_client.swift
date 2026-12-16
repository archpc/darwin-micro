import Foundation
import XPC

let args = CommandLine.arguments
guard args.count >= 4 else {
    fputs("usage: plugin_client <label> <container-id> <stdout-file>\n", stderr)
    exit(2)
}
let label = args[1]
let uuid = args[2]
let outputPath = args[3]
let routeKey = "com.apple.container.xpc.route"
let errorKey = "com.apple.container.xpc.error"

func route(_ connection: xpc_connection_t, _ name: String, _ configure: (xpc_object_t) -> Void = { _ in }) -> xpc_object_t {
    let msg = xpc_dictionary_create_empty()
    xpc_dictionary_set_string(msg, routeKey, name)
    configure(msg)
    let reply = xpc_connection_send_message_with_reply_sync(connection, msg)
    if let data = getData(reply, errorKey), let text = String(data: data, encoding: .utf8) {
        fputs("route \(name) error: \(text)\n", stderr)
        exit(1)
    }
    return reply
}

func getData(_ obj: xpc_object_t, _ key: String) -> Data? {
    var length = 0
    guard let bytes = xpc_dictionary_get_data(obj, key, &length), length > 0 else { return nil }
    return Data(bytes: bytes, count: length)
}

func setData(_ obj: xpc_object_t, _ key: String, _ data: Data) {
    data.withUnsafeBytes { raw in
        if let base = raw.baseAddress { xpc_dictionary_set_data(obj, key, base, data.count) }
    }
}

let service = xpc_connection_create_mach_service(label, nil, 0)
xpc_connection_set_event_handler(service, { _ in })
xpc_connection_activate(service)
let endpointReply = route(service, "com.apple.container.runtime/createEndpoint")
guard let endpoint = xpc_dictionary_get_value(endpointReply, "runtimeServiceEndpoint") else {
    fputs("missing runtime endpoint\n", stderr)
    exit(1)
}
let main = xpc_connection_create_from_endpoint(endpoint)
xpc_connection_set_event_handler(main, { _ in })
xpc_connection_activate(main)

let outFD = open(outputPath, O_CREAT | O_WRONLY | O_TRUNC, 0o600)
guard outFD >= 0 else { fputs("cannot open output file\n", stderr); exit(1) }

_ = route(main, "com.apple.container.runtime/bootstrap") { msg in
    xpc_dictionary_set_value(msg, "stdout", xpc_fd_create(outFD))
    setData(msg, "dynamicEnv", Data("{}".utf8))
    setData(msg, "networkBootstrapInfos", Data("[]".utf8))
}
close(outFD)

_ = route(main, "com.apple.container.runtime/state")
_ = route(main, "com.apple.container.runtime/start") { msg in
    xpc_dictionary_set_string(msg, "id", uuid)
}
let waitReply = route(main, "com.apple.container.runtime/wait") { msg in
    xpc_dictionary_set_string(msg, "id", uuid)
}
let rc = xpc_dictionary_get_int64(waitReply, "exitCode")
let stateReply = route(main, "com.apple.container.runtime/state")
if let data = getData(stateReply, "snapshot"), let text = String(data: data, encoding: .utf8) {
    print("state=\(text)")
}
_ = route(main, "com.apple.container.runtime/stop")
_ = route(main, "com.apple.container.runtime/shutdown")
print("plugin_exit_code=\(rc)")
exit(rc == 0 ? 0 : 1)
