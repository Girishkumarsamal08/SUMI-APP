import Foundation
import AVFoundation
import Speech
import UIKit

public final class VoiceSessionManager: NSObject, AVAudioPlayerDelegate, AVSpeechSynthesizerDelegate {
    public static let shared = VoiceSessionManager()

    private let audioEngine = AVAudioEngine()
    private let speechRecognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-IN"))
    private let synthesizer = AVSpeechSynthesizer()
    private var recognitionRequest: SFSpeechAudioBufferRecognitionRequest?
    private var recognitionTask: SFSpeechRecognitionTask?
    private var audioPlayer: AVAudioPlayer?

    private var isSpeaking = false
    private var onFinalSilenceTimer: Timer?
    private var lastPartialText = ""
    private var pendingAfterSpeechState: MITOState = .idle

    private let sleepPhrases = [
        "go to sleep", "you can sleep", "sleep now", "sleep baby", "sleep mito",
        "good night", "goodnight", "so jao", "sojao", "stop listening", "turn off", "bye bye"
    ]
    private let wakePhrases = [
        "wake up", "hey mito", "hi mito", "hello mito", "utho", "uth jao", "come back"
    ]

    private override init() {
        super.init()
        synthesizer.delegate = self
    }

    public func requestPermissionsAndStart() {
        SFSpeechRecognizer.requestAuthorization { [weak self] authStatus in
            guard authStatus == .authorized else { return }
            AVAudioSession.sharedInstance().requestRecordPermission { granted in
                guard granted else { return }
                DispatchQueue.main.async {
                    self?.configureAudioSession()
                    self?.startContinuousListening()
                }
            }
        }
    }

    private func configureAudioSession() {
        let session = AVAudioSession.sharedInstance()
        try? session.setCategory(.playAndRecord, mode: .voiceChat, options: [.defaultToSpeaker, .allowBluetooth, .mixWithOthers])
        try? session.setActive(true, options: .notifyOthersOnDeactivation)
    }

    public func startContinuousListening() {
        guard MITOStore.shared.isMicEnabled else { return }
        stopListening()

        guard let recognizer = speechRecognizer, recognizer.isAvailable else { return }

        let request = SFSpeechAudioBufferRecognitionRequest()
        request.shouldReportPartialResults = true
        self.recognitionRequest = request

        let inputNode = audioEngine.inputNode
        let format = inputNode.outputFormat(forBus: 0)
        inputNode.removeTap(onBus: 0)
        inputNode.installTap(onBus: 0, bufferSize: 1024, format: format) { [weak self] buffer, _ in
            self?.recognitionRequest?.append(buffer)
        }

        audioEngine.prepare()
        do {
            try audioEngine.start()
        } catch {
            print("[MITO iOS Voice] Audio engine start failed: \(error)")
            return
        }

        recognitionTask = recognizer.recognitionTask(with: request) { [weak self] result, error in
            guard let self = self else { return }
            if let result = result {
                let text = result.bestTranscription.formattedString.trimmingCharacters(in: .whitespacesAndNewlines)
                if !text.isEmpty {
                    // Instant barge-in if speaking
                    if self.isSpeaking && text.count > 4 {
                        self.stopSpeaking()
                    }
                    self.lastPartialText = text
                    DispatchQueue.main.async {
                        if MITOStore.shared.state.isAwake {
                            MITOStore.shared.interimTranscript = text
                        }
                    }
                    self.scheduleEndOfUtteranceCommit(text: text, isFinal: result.isFinal)
                }
            }
            if error != nil || (result?.isFinal == true) {
                self.stopListening()
                if MITOStore.shared.isMicEnabled {
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) {
                        self.startContinuousListening()
                    }
                }
            }
        }
    }

    public func stopListening() {
        onFinalSilenceTimer?.invalidate()
        audioEngine.stop()
        audioEngine.inputNode.removeTap(onBus: 0)
        recognitionRequest?.endAudio()
        recognitionTask?.cancel()
        recognitionRequest = nil
        recognitionTask = nil
    }

    private func scheduleEndOfUtteranceCommit(text: String, isFinal: Bool) {
        onFinalSilenceTimer?.invalidate()
        let delay: TimeInterval = isFinal ? 0.1 : 1.15
        onFinalSilenceTimer = Timer.scheduledTimer(withTimeInterval: delay, repeats: false) { [weak self] _ in
            guard let self = self else { return }
            let spoken = self.lastPartialText.trimmingCharacters(in: .whitespacesAndNewlines)
            self.lastPartialText = ""
            DispatchQueue.main.async {
                MITOStore.shared.interimTranscript = ""
            }
            guard !spoken.isEmpty else { return }
            self.handleUserUtterance(spoken)
        }
    }

    public func handleUserUtterance(_ text: String) {
        let lower = text.lowercased()
        let isAwake = MITOStore.shared.state.isAwake

        if !isAwake {
            if wakePhrases.contains(where: { lower.contains($0) }) {
                wakeAndGreet()
            }
            return
        }

        MITOStore.shared.addMessage(isUser: true, text: text)

        if sleepPhrases.contains(where: { lower.contains($0) }) {
            enterSleep()
            return
        }

        MITOStore.shared.update(state: .thinking, caption: "“\(text)”")
        MITOBridgeClient.shared.sendChat(text) { [weak self] reply, nextState, action in
            guard let self = self else { return }
            if !reply.isEmpty {
                MITOStore.shared.addMessage(isUser: false, text: reply)
            }
            if action == "sleep" || nextState == .sleeping {
                self.speak(reply.isEmpty ? "Good night! Call me whenever you need me." : reply, after: .sleeping)
            } else {
                self.speak(reply, after: .idle, during: nextState == .happy ? .happy : .speaking)
            }
            MITOBridgeClient.shared.fetchReminders()
        }
    }

    public func wakeAndGreet() {
        DispatchQueue.main.async {
            UIApplication.shared.isIdleTimerDisabled = true
            MITOStore.shared.update(state: .greeting, caption: "Waking up for you…")
        }
        MITOBridgeClient.shared.fetchGreeting(wake: true) { [weak self] greeting in
            MITOStore.shared.addMessage(isUser: false, text: greeting)
            self?.speak(greeting, after: .idle, during: .happy)
        }
    }

    public func enterSleep() {
        MITOBridgeClient.shared.sendCommand("sleep") { [weak self] reply in
            let line = reply ?? "Okay, I'm going to sleep. Tap me or say Hey MITO whenever you need me!"
            MITOStore.shared.addMessage(isUser: false, text: line)
            self?.speak(line, after: .sleeping, during: .speaking)
        }
    }

    public func stopSpeaking() {
        isSpeaking = false
        audioPlayer?.stop()
        audioPlayer = nil
        if synthesizer.isSpeaking {
            synthesizer.stopSpeaking(at: .immediate)
        }
    }

    public func speak(_ text: String, after: MITOState = .idle, during: MITOState = .speaking) {
        let clean = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !clean.isEmpty, MITOStore.shared.isVoiceOutputEnabled else {
            applyPostSpeechState(after)
            return
        }

        stopSpeaking()
        isSpeaking = true
        pendingAfterSpeechState = after
        MITOStore.shared.update(state: during, caption: clean)

        MITOBridgeClient.shared.fetchTTSAudio(for: clean) { [weak self] data in
            guard let self = self else { return }
            DispatchQueue.main.async {
                if let data = data, let player = try? AVAudioPlayer(data: data) {
                    player.delegate = self
                    self.audioPlayer = player
                    player.play()
                } else {
                    self.fallbackSpeak(clean)
                }
            }
        }
    }

    private func fallbackSpeak(_ text: String) {
        let utterance = AVSpeechUtterance(string: text)
        utterance.voice = AVSpeechSynthesisVoice(language: "en-IN") ?? AVSpeechSynthesisVoice(language: "en-US")
        utterance.rate = 0.50
        utterance.pitchMultiplier = 1.08
        synthesizer.speak(utterance)
    }

    private func applyPostSpeechState(_ state: MITOState) {
        isSpeaking = false
        DispatchQueue.main.async {
            if state == .sleeping {
                UIApplication.shared.isIdleTimerDisabled = false
                MITOStore.shared.update(state: .sleeping, caption: "Sleeping… Tap or say Hey MITO")
            } else {
                UIApplication.shared.isIdleTimerDisabled = true
                MITOStore.shared.update(state: MITOStore.shared.isMicEnabled ? .listening : .idle)
            }
        }
    }

    public func audioPlayerDidFinishPlaying(_ player: AVAudioPlayer, successfully flag: Bool) {
        applyPostSpeechState(pendingAfterSpeechState)
    }

    public func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        applyPostSpeechState(pendingAfterSpeechState)
    }
}
