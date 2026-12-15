import Foundation
import Virtualization

final class VMDelegate: NSObject, VZVirtualMachineDelegate {
    func guestDidStop(_ virtualMachine: VZVirtualMachine) {
        FileHandle.standardError.write("vzprobe: guest stopped\n".data(using: .utf8)!)
        exit(0)
    }
    func virtualMachine(_ virtualMachine: VZVirtualMachine, didStopWithError error: Error) {
        FileHandle.standardError.write("vzprobe: guest stopped with error: \(error)\n".data(using: .utf8)!)
        exit(1)
    }
}

let args = CommandLine.arguments
guard args.count >= 3 else {
    FileHandle.standardError.write("usage: vzprobe <disk.img> <vars.bin> [seconds]\n".data(using: .utf8)!)
    exit(2)
}
let diskURL = URL(fileURLWithPath: args[1])
let varsURL = URL(fileURLWithPath: args[2])
let seconds = args.count > 3 ? (Double(args[3]) ?? 10.0) : 10.0

let platform = VZGenericPlatformConfiguration()
let bootLoader = VZEFIBootLoader()
let fm = FileManager.default
if fm.fileExists(atPath: varsURL.path) {
    bootLoader.variableStore = VZEFIVariableStore(url: varsURL)
} else {
    do {
        bootLoader.variableStore = try VZEFIVariableStore(creatingVariableStoreAt: varsURL, options: [])
    } catch {
        FileHandle.standardError.write("vzprobe: variable store: \(error)\n".data(using: .utf8)!)
        exit(1)
    }
}

let attachment: VZDiskImageStorageDeviceAttachment
do {
    attachment = try VZDiskImageStorageDeviceAttachment(url: diskURL, readOnly: false)
} catch {
    FileHandle.standardError.write("vzprobe: disk attachment: \(error)\n".data(using: .utf8)!)
    exit(1)
}
let block = VZVirtioBlockDeviceConfiguration(attachment: attachment)

let serial = VZVirtioConsoleDeviceSerialPortConfiguration()
serial.attachment = VZFileHandleSerialPortAttachment(
    fileHandleForReading: FileHandle.standardInput,
    fileHandleForWriting: FileHandle.standardOutput)

let config = VZVirtualMachineConfiguration()
config.platform = platform
config.bootLoader = bootLoader
config.cpuCount = 2
config.memorySize = 512 * 1024 * 1024
config.storageDevices = [block]
config.serialPorts = [serial]
config.entropyDevices = [VZVirtioEntropyDeviceConfiguration()]

do {
    try config.validate()
} catch {
    FileHandle.standardError.write("vzprobe: invalid configuration: \(error)\n".data(using: .utf8)!)
    exit(1)
}

let vm = VZVirtualMachine(configuration: config)
let delegate = VMDelegate()
vm.delegate = delegate
FileHandle.standardError.write("vzprobe: starting\n".data(using: .utf8)!)

DispatchQueue.main.async {
    vm.start { result in
        switch result {
        case .success:
            FileHandle.standardError.write("vzprobe: started\n".data(using: .utf8)!)
        case .failure(let error):
            FileHandle.standardError.write("vzprobe: start failed: \(error)\n".data(using: .utf8)!)
            exit(1)
        }
    }
    DispatchQueue.main.asyncAfter(deadline: .now() + seconds) {
        FileHandle.standardError.write("vzprobe: timeout, stopping\n".data(using: .utf8)!)
        vm.stop { _ in exit(124) }
    }
}
RunLoop.main.run()
