import Foundation
import Virtualization

private let stateLock = NSLock()
private var terminating = false

func finish(_ status: Int32, _ message: String) -> Never {
    stateLock.lock()
    if !terminating {
        terminating = true
        FileHandle.standardError.write(message.data(using: .utf8)!)
    }
    stateLock.unlock()
    exit(status)
}

func fail(_ message: String, code: Int32 = 1) -> Never {
    FileHandle.standardError.write("vzprobe: \(message)\n".data(using: .utf8)!)
    exit(code)
}

final class VMDelegate: NSObject, VZVirtualMachineDelegate {
    func guestDidStop(_ virtualMachine: VZVirtualMachine) {
        finish(0, "vzprobe: guest stopped\n")
    }

    func virtualMachine(_ virtualMachine: VZVirtualMachine, didStopWithError error: Error) {
        finish(1, "vzprobe: guest stopped with error: \(error)\n")
    }
}

let usage = "usage: vzprobe [--reuse-vars] [--writable-disk] <disk.img> <vars.bin> [seconds]"
var reuseVars = false
var writableDisk = false
var positional: [String] = []
var args = Array(CommandLine.arguments.dropFirst())
while let arg = args.first {
    args.removeFirst()
    if arg == "--reuse-vars" {
        reuseVars = true
    } else if arg == "--writable-disk" {
        writableDisk = true
    } else if arg == "--" {
        positional.append(contentsOf: args)
        args.removeAll()
    } else if arg.hasPrefix("-") {
        fail("unknown option \(arg)\n\(usage)", code: 2)
    } else {
        positional.append(arg)
    }
}
guard positional.count == 2 || positional.count == 3 else {
    fail(usage, code: 2)
}
let diskURL = URL(fileURLWithPath: positional[0])
let varsURL = URL(fileURLWithPath: positional[1])
var seconds = 10.0
if positional.count == 3 {
    guard let value = Double(positional[2]), value.isFinite, value > 0 else {
        fail("timeout must be a finite positive number of seconds\n\(usage)", code: 2)
    }
    seconds = value
}
let fm = FileManager.default
guard fm.fileExists(atPath: diskURL.path) else {
    fail("disk image does not exist: \(diskURL.path)", code: 2)
}
if fm.fileExists(atPath: varsURL.path) && !reuseVars {
    fail("EFI variable store already exists: \(varsURL.path) (pass a fresh path or --reuse-vars)", code: 2)
}

let platform = VZGenericPlatformConfiguration()
let bootLoader = VZEFIBootLoader()
do {
    if fm.fileExists(atPath: varsURL.path) {
        bootLoader.variableStore = VZEFIVariableStore(url: varsURL)
    } else {
        bootLoader.variableStore = try VZEFIVariableStore(creatingVariableStoreAt: varsURL, options: [])
    }
} catch {
    fail("variable store: \(error)")
}

let attachment: VZDiskImageStorageDeviceAttachment
do {
    attachment = try VZDiskImageStorageDeviceAttachment(url: diskURL, readOnly: !writableDisk)
} catch {
    fail("disk attachment: \(error)")
}
let block = VZVirtioBlockDeviceConfiguration(attachment: attachment)

let serial = VZVirtioConsoleDeviceSerialPortConfiguration()
serial.attachment = VZFileHandleSerialPortAttachment(
    fileHandleForReading: FileHandle.standardInput,
    fileHandleForWriting: FileHandle.standardOutput)

let config = VZVirtualMachineConfiguration()
config.platform = platform
config.bootLoader = bootLoader
// Darwin/mu currently registers CPU 0 only; request exactly the supported topology.
config.cpuCount = 1
config.memorySize = 512 * 1024 * 1024
config.storageDevices = [block]
config.serialPorts = [serial]
config.entropyDevices = [VZVirtioEntropyDeviceConfiguration()]

do {
    try config.validate()
} catch {
    fail("invalid configuration: \(error)")
}

let vm = VZVirtualMachine(configuration: config)
let delegate = VMDelegate()
vm.delegate = delegate
FileHandle.standardError.write("vzprobe: starting\n".data(using: .utf8)!)

DispatchQueue.main.async {
    vm.start { result in
        DispatchQueue.main.async {
            switch result {
            case .success:
                FileHandle.standardError.write("vzprobe: started\n".data(using: .utf8)!)
            case .failure(let error):
                finish(1, "vzprobe: start failed: \(error)\n")
            }
        }
    }
    DispatchQueue.main.asyncAfter(deadline: .now() + seconds) {
        stateLock.lock()
        let alreadyExiting = terminating
        stateLock.unlock()
        if alreadyExiting { return }
        FileHandle.standardError.write("vzprobe: timeout, stopping\n".data(using: .utf8)!)
        vm.stop { error in
            DispatchQueue.main.async {
                if let error {
                    finish(124, "vzprobe: timeout stop failed: \(error)\n")
                } else {
                    finish(124, "vzprobe: timeout stopped\n")
                }
            }
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 5) {
            finish(124, "vzprobe: timeout stop did not finish\n")
        }
    }
}
RunLoop.main.run()
