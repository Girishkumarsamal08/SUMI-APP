import SwiftUI
import AppKit
import AVFoundation

@main
struct MITOApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) var appDelegate

    var body: some Scene {
        Settings {
            EmptyView()
        }
    }
}

class AppDelegate: NSObject, NSApplicationDelegate {
    var windowController: TransparentWindowController?
    var pythonProcess: Process?
    var statusItem: NSStatusItem?
    var roamMenuItem: NSMenuItem?
    var micMenuItem: NSMenuItem?

    func applicationDidFinishLaunching(_ notification: Notification) {
        let contentView = ContentView()
        let controller = TransparentWindowController(rootView: AnyView(contentView))
        controller.showWindow(nil)
        self.windowController = controller

        if let window = controller.window {
            SumiMotionController.shared.attach(window: window)
        }

        setupStatusItem()
        launchPythonBackendIfNeeded()
        MITORuntimeBridge.shared.connect()

        // Start native macOS mic + speech output immediately so Sumi greets you aloud & listens!
        SumiVoiceEngine.shared.bootAndGreet()
        print("[Sumi] Living 3D desktop companion launched with native voice.")
    }

    private func setupStatusItem() {
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        if let button = statusItem?.button {
            button.title = "Sumi"
        }

        let menu = NSMenu()
        let micItem = NSMenuItem(title: "Mic Listening", action: #selector(toggleMic), keyEquivalent: "m")
        micItem.state = .on
        self.micMenuItem = micItem
        menu.addItem(micItem)

        menu.addItem(NSMenuItem(title: "Say Hello / Wave Arm", action: #selector(waveSumi), keyEquivalent: "h"))
        menu.addItem(NSMenuItem(title: "Test Voice (Speak)", action: #selector(testVoice), keyEquivalent: "t"))
        menu.addItem(NSMenuItem(title: "Look at My Screen", action: #selector(lookAtScreen), keyEquivalent: "e"))
        menu.addItem(NSMenuItem.separator())
        menu.addItem(NSMenuItem(title: "Recognize Me", action: #selector(recognizeOwner), keyEquivalent: "k"))
        menu.addItem(NSMenuItem(title: "Learn My Face", action: #selector(enrollOwner), keyEquivalent: "f"))
        menu.addItem(NSMenuItem.separator())
        menu.addItem(NSMenuItem(title: "Laugh", action: #selector(laughSumi), keyEquivalent: "l"))
        menu.addItem(NSMenuItem(title: "Sit on Chair", action: #selector(sitSumi), keyEquivalent: "c"))
        menu.addItem(NSMenuItem(title: "Go to Bed (Sleep)", action: #selector(sleepSumi), keyEquivalent: "s"))
        menu.addItem(NSMenuItem(title: "Wake Sumi", action: #selector(wakeSumi), keyEquivalent: "w"))
        menu.addItem(NSMenuItem(title: "Walk Around Now", action: #selector(walkSumi), keyEquivalent: "r"))

        let roamItem = NSMenuItem(title: "Auto-Roam Desktop", action: #selector(toggleRoam), keyEquivalent: "")
        roamItem.state = .on
        self.roamMenuItem = roamItem
        menu.addItem(roamItem)

        menu.addItem(NSMenuItem(title: "Enable All Permissions", action: #selector(enablePermissions), keyEquivalent: "p"))
        menu.addItem(NSMenuItem.separator())
        menu.addItem(NSMenuItem(title: "Quit Sumi", action: #selector(quitApp), keyEquivalent: "q"))

        statusItem?.menu = menu
    }

    @objc func toggleMic() {
        let next = !MITOStateStore.shared.isMicEnabled
        micMenuItem?.state = next ? .on : .off
        SumiVoiceEngine.shared.setMicEnabled(next)
    }

    @objc func waveSumi() {
        let line = "Hello! I'm right here with you."
        SumiMotionController.shared.triggerWave(message: line)
        SumiVoiceEngine.shared.speak(line)
    }

    @objc func testVoice() {
        let line = "Hi! I can hear you and speak out loud now!"
        SumiMotionController.shared.triggerWave(message: line)
        SumiVoiceEngine.shared.speak(line)
    }

    @objc func lookAtScreen() {
        SumiVoiceEngine.shared.sendToBackend("Look at my screen and tell me what I am doing.")
    }

    @objc func recognizeOwner() {
        SumiVoiceEngine.shared.sendToBackend("Do you recognize me?")
    }

    @objc func enrollOwner() {
        SumiVoiceEngine.shared.sendToBackend("Learn my face please.")
    }

    @objc func laughSumi() {
        let line = "Hahaha! That was funny!"
        SumiMotionController.shared.triggerLaugh(message: line)
        SumiVoiceEngine.shared.speak(line)
    }

    @objc func sitSumi() {
        let line = "Okay, bringing up my cozy chair!"
        SumiMotionController.shared.triggerSitOnChair(message: line)
        SumiVoiceEngine.shared.speak(line)
    }

    @objc func walkSumi() {
        SumiMotionController.shared.triggerWalkNow()
    }

    @objc func toggleRoam() {
        let store = MITOStateStore.shared
        store.isRoamingEnabled.toggle()
        roamMenuItem?.state = store.isRoamingEnabled ? .on : .off
        if !store.isRoamingEnabled {
            store.currentState = .idle
            store.activeSprite = "front"
        } else {
            SumiMotionController.shared.triggerWalkNow()
        }
    }

    @objc func wakeSumi() {
        MITORuntimeBridge.shared.sendCommand(action: "wake")
        SumiMotionController.shared.wakeFromBed()
        SumiVoiceEngine.shared.speak("Hey! I'm awake! What do you need?")
    }

    @objc func sleepSumi() {
        MITORuntimeBridge.shared.sendCommand(action: "sleep")
        SumiVoiceEngine.shared.speak("Okay, good night! Taking a cozy nap now.") {
            SumiMotionController.shared.enterBedSleep()
        }
    }

    @objc func enablePermissions() {
        SumiVoiceEngine.shared.autoEnableAllPermissions()
    }

    @objc func quitApp() {
        SumiVoiceEngine.shared.stopListening()
        SumiVoiceEngine.shared.stopSpeaking()
        SumiMotionController.shared.stop()
        NSApplication.shared.terminate(nil)
    }

    private func launchPythonBackendIfNeeded() {
        if isPortOpen(port: 8080) {
            print("[Sumi] Python backend already running on port 8080.")
            return
        }

        let bundleParent = Bundle.main.bundleURL.deletingLastPathComponent().path
        let candidateDirs = [
            bundleParent,
            FileManager.default.currentDirectoryPath,
            "/Users/girishkumarsamal/Downloads/MITO app"
        ]
        let projectDir = candidateDirs.first {
            FileManager.default.fileExists(atPath: "\($0)/Main.py")
        } ?? bundleParent
        let scriptPath = "\(projectDir)/run_mito.sh"

        let process = Process()
        process.currentDirectoryURL = URL(fileURLWithPath: projectDir)
        var env = ProcessInfo.processInfo.environment
        env["PYTHONUNBUFFERED"] = "1"
        env["MITO_NO_LOCAL_LIVE"] = "1"
        env["MITO_HEADLESS"] = "1"
        process.environment = env

        // Log backend output cleanly to /tmp/sumi_backend.log for easy debugging
        let logURL = URL(fileURLWithPath: "/tmp/sumi_backend.log")
        FileManager.default.createFile(atPath: logURL.path, contents: nil)
        if let fh = try? FileHandle(forWritingTo: logURL) {
            process.standardOutput = fh
            process.standardError = fh
        }

        if FileManager.default.fileExists(atPath: scriptPath) {
            process.executableURL = URL(fileURLWithPath: "/bin/bash")
            process.arguments = [scriptPath]
        } else {
            process.executableURL = URL(fileURLWithPath: "/Library/Frameworks/Python.framework/Versions/3.10/bin/python3")
            process.arguments = ["\(projectDir)/Main.py"]
        }

        do {
            try process.run()
            self.pythonProcess = process
            print("[Sumi] Spawned Python backend (PID: \(process.processIdentifier)) -> /tmp/sumi_backend.log")
        } catch {
            print("[Sumi] Failed to auto-spawn Python backend: \(error)")
        }
    }

    private func isPortOpen(port: Int) -> Bool {
        var addr = sockaddr_in()
        addr.sin_family = sa_family_t(AF_INET)
        addr.sin_port = in_port_t(port).bigEndian
        addr.sin_addr.s_addr = inet_addr("127.0.0.1")

        let sock = socket(AF_INET, SOCK_STREAM, 0)
        if sock < 0 { return false }
        defer { close(sock) }

        let result = withUnsafePointer(to: &addr) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                connect(sock, $0, socklen_t(MemoryLayout<sockaddr_in>.size))
            }
        }
        return result == 0
    }

    func applicationWillTerminate(_ notification: Notification) {
        SumiVoiceEngine.shared.stopListening()
        SumiVoiceEngine.shared.stopSpeaking()
        SumiMotionController.shared.stop()
        if let process = pythonProcess, process.isRunning {
            process.terminate()
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        return false
    }
}
