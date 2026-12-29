import Foundation
import AVFoundation
import Speech
import CoreGraphics
import AppKit

/// Native macOS voice engine inside Sumi.app:
/// - ZERO self-echo loop: pauses mic capture while Sumi speaks + 0.45s tail cooldown
/// - ALWAYS completes 100% of every response fluently without cutting herself off
/// - Cleanly resets SFSpeechRecognizer after every utterance so transcripts NEVER accumulate
/// - Executes backend actions (sit on chair, move to Finder/window/side, laugh, wave, bed sleep, vision, owner recognition)
public final class SumiVoiceEngine: NSObject, AVAudioPlayerDelegate, AVSpeechSynthesizerDelegate {
    public static let shared = SumiVoiceEngine()

    private let audioEngine = AVAudioEngine()
    private var speechRecognizer: SFSpeechRecognizer?
    private let synthesizer = AVSpeechSynthesizer()
    private var recognitionRequest: SFSpeechAudioBufferRecognitionRequest?
    private var recognitionTask: SFSpeechRecognitionTask?
    private var audioPlayer: AVAudioPlayer?

    private var silenceTimer: Timer?
    private var lastPartialText = ""
    private var isSpeaking = false
    private var isSendingQuery = false
    private var shouldKeepListening = true
    private var isRestartingListener = false
    private var postSpeechAction: (() -> Void)?
    private var hasGreeted = false
    private var backendBaseURL = "http://127.0.0.1:8080"
    private var lastSpokenTime: TimeInterval = 0

    // Prevent stale callbacks from a cancelled recognitionTask from mutating state
    private var activeTaskID: UUID = UUID()

    private let sleepPhrases = [
        "go to sleep", "you can sleep", "sleep now", "sleep sumi", "go to bed",
        "bring your bed", "good night", "goodnight", "so jao", "sojao",
        "stop listening", "bye bye", "bye sumi", "take a nap"
    ]
    private let wakePhrases = [
        "wake up", "hey sumi", "hi sumi", "hello sumi", "sumi", "utho", "uth jao", "come back"
    ]

    private var lastVoiceRate: Float = 0.50
    private var lastVoicePitch: Float = 1.09
    private var permissionPollTimer: Timer?

    private override init() {
        super.init()
        synthesizer.delegate = self
        speechRecognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-IN"))
            ?? SFSpeechRecognizer(locale: Locale(identifier: "en-US"))
    }

    public func bootAndGreet() {
        guard !hasGreeted else { return }
        hasGreeted = true

        // Auto-enable runtime settings immediately on app launch
        DispatchQueue.main.async {
            MITOStateStore.shared.isMicEnabled = true
            MITOStateStore.shared.isRoamingEnabled = true
        }

        // Automatically trigger & request every macOS permission Sumi needs
        autoEnableAllPermissions()
        greetAfterBackendReady(attempt: 0)
    }

    public func autoEnableAllPermissions() {
        // 1. Speech Recognition
        SFSpeechRecognizer.requestAuthorization { [weak self] speechStatus in
            print("[SumiVoice] Speech authorization: \(speechStatus.rawValue)")
            // 2. Microphone
            AVCaptureDevice.requestAccess(for: .audio) { micGranted in
                print("[SumiVoice] Microphone authorization: \(micGranted)")
                // 3. Camera (for optional owner face recognition)
                if AVCaptureDevice.authorizationStatus(for: .video) == .notDetermined {
                    AVCaptureDevice.requestAccess(for: .video) { camGranted in
                        print("[SumiVoice] Camera authorization: \(camGranted)")
                    }
                }
                // 4. Screen Recording preflight (prompts macOS dialog once if not yet granted)
                DispatchQueue.main.async {
                    if !CGPreflightScreenCaptureAccess() {
                        _ = CGRequestScreenCaptureAccess()
                    }
                    guard let self = self else { return }
                    if micGranted && speechStatus == .authorized {
                        self.permissionPollTimer?.invalidate()
                        self.permissionPollTimer = nil
                        if !self.isSpeaking && !self.isSendingQuery {
                            self.startListening()
                        }
                    } else {
                        // Open exact Settings pane if denied, and poll so listening starts automatically once granted!
                        if !micGranted {
                            self.openPrivacyPane("Privacy_Microphone")
                        } else if speechStatus == .denied || speechStatus == .restricted {
                            self.openPrivacyPane("Privacy_SpeechRecognition")
                        }
                        self.startPermissionPolling()
                    }
                }
            }
        }
    }

    private func openPrivacyPane(_ anchor: String) {
        if let url = URL(string: "x-apple.systempreferences:com.apple.preference.security?\(anchor)") {
            NSWorkspace.shared.open(url)
        }
    }

    private func startPermissionPolling() {
        permissionPollTimer?.invalidate()
        permissionPollTimer = Timer.scheduledTimer(withTimeInterval: 3.0, repeats: true) { [weak self] timer in
            guard let self = self else { timer.invalidate(); return }
            let micOK = AVCaptureDevice.authorizationStatus(for: .audio) == .authorized
            let speechOK = SFSpeechRecognizer.authorizationStatus() == .authorized
            if micOK && speechOK {
                timer.invalidate()
                self.permissionPollTimer = nil
                if !self.isSpeaking && !self.isSendingQuery {
                    self.startListening()
                }
            }
        }
    }

    private func greetAfterBackendReady(attempt: Int) {
        guard let url = URL(string: "\(backendBaseURL)/api/greeting?wake=1") else {
            speak("Hey! I'm Sumi. I'm awake and listening to you.")
            return
        }
        var req = URLRequest(url: url)
        req.timeoutInterval = 2.0
        URLSession.shared.dataTask(with: req) { [weak self] data, resp, _ in
            guard let self = self else { return }
            if let data = data,
               let http = resp as? HTTPURLResponse, http.statusCode == 200,
               let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
               let greeting = json["greeting"] as? String, !greeting.isEmpty {
                DispatchQueue.main.async {
                    MITOStateStore.shared.isConnected = true
                    SumiMotionController.shared.triggerWave(message: greeting)
                    self.speak(greeting)
                }
                return
            }
            if attempt < 6 {
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) {
                    self.greetAfterBackendReady(attempt: attempt + 1)
                }
            } else {
                DispatchQueue.main.async {
                    let fallback = "Hey! I'm Sumi, right here on your desktop. How can I help you?"
                    SumiMotionController.shared.triggerWave(message: fallback)
                    self.speak(fallback)
                }
            }
        }.resume()
    }

    public func setMicEnabled(_ enabled: Bool) {
        shouldKeepListening = enabled
        DispatchQueue.main.async {
            MITOStateStore.shared.isMicEnabled = enabled
        }
        if enabled && !isSpeaking && !isSendingQuery {
            startListening()
        } else {
            stopListening()
        }
    }

    public func startListening() {
        // NEVER listen while Sumi is speaking or waiting for her brain!
        guard shouldKeepListening, !isSpeaking, !isSendingQuery, !isRestartingListener else { return }
        guard AVCaptureDevice.authorizationStatus(for: .audio) == .authorized else { return }
        guard SFSpeechRecognizer.authorizationStatus() == .authorized else { return }

        stopListening()

        guard let recognizer = speechRecognizer, recognizer.isAvailable else {
            DispatchQueue.main.async {
                MITOStateStore.shared.isMicListening = false
            }
            return
        }

        let request = SFSpeechAudioBufferRecognitionRequest()
        request.shouldReportPartialResults = true
        self.recognitionRequest = request
        self.lastPartialText = ""

        let taskID = UUID()
        self.activeTaskID = taskID

        let inputNode = audioEngine.inputNode
        let format = inputNode.outputFormat(forBus: 0)
        guard format.sampleRate > 0 && format.channelCount > 0 else { return }

        inputNode.removeTap(onBus: 0)
        inputNode.installTap(onBus: 0, bufferSize: 1024, format: format) { [weak self] buffer, _ in
            guard let self = self, !self.isSpeaking, !self.isSendingQuery else { return }
            self.recognitionRequest?.append(buffer)
        }

        audioEngine.prepare()
        do {
            try audioEngine.start()
            DispatchQueue.main.async {
                MITOStateStore.shared.isMicListening = true
            }
        } catch {
            print("[SumiVoice] Audio engine start error: \(error)")
            DispatchQueue.main.async {
                MITOStateStore.shared.isMicListening = false
            }
            return
        }

        recognitionTask = recognizer.recognitionTask(with: request) { [weak self] result, error in
            guard let self = self, self.activeTaskID == taskID else { return }
            // Ignore any late buffer while speaking/sending
            if self.isSpeaking || self.isSendingQuery {
                return
            }
            if let result = result {
                let text = result.bestTranscription.formattedString.trimmingCharacters(in: .whitespacesAndNewlines)
                if !text.isEmpty {
                    self.lastPartialText = text
                    DispatchQueue.main.async {
                        if MITOStateStore.shared.currentState != .sleeping {
                            MITOStateStore.shared.statusMessage = text
                            MITOStateStore.shared.showBubble = true
                            SumiMotionController.shared.noteConversationActivity()
                            SumiMotionController.shared.enterListeningState()
                        }
                    }
                    self.scheduleCommit(isFinal: result.isFinal, taskID: taskID)
                }
            }
            if error != nil || (result?.isFinal == true) {
                if self.activeTaskID == taskID {
                    let pending = self.lastPartialText.trimmingCharacters(in: .whitespacesAndNewlines)
                    self.stopListening()
                    if !pending.isEmpty && !self.isSpeaking && !self.isSendingQuery {
                        self.handleUtterance(pending)
                    } else if self.shouldKeepListening && !self.isSpeaking && !self.isSendingQuery {
                        self.restartListeningSoon(delay: 0.4)
                    }
                }
            }
        }
    }

    private func restartListeningSoon(delay: TimeInterval) {
        guard shouldKeepListening, !isSpeaking, !isSendingQuery else { return }
        isRestartingListener = true
        DispatchQueue.main.asyncAfter(deadline: .now() + delay) { [weak self] in
            guard let self = self else { return }
            self.isRestartingListener = false
            if self.shouldKeepListening && !self.isSpeaking && !self.isSendingQuery {
                self.startListening()
            }
        }
    }

    public func stopListening() {
        activeTaskID = UUID()
        silenceTimer?.invalidate()
        silenceTimer = nil
        lastPartialText = ""
        if audioEngine.isRunning {
            audioEngine.stop()
        }
        audioEngine.inputNode.removeTap(onBus: 0)
        recognitionRequest?.endAudio()
        recognitionTask?.cancel()
        recognitionRequest = nil
        recognitionTask = nil
        DispatchQueue.main.async {
            MITOStateStore.shared.isMicListening = false
        }
    }

    private func scheduleCommit(isFinal: Bool, taskID: UUID) {
        silenceTimer?.invalidate()
        let delay: TimeInterval = isFinal ? 0.12 : 1.05
        silenceTimer = Timer.scheduledTimer(withTimeInterval: delay, repeats: false) { [weak self] _ in
            guard let self = self, self.activeTaskID == taskID else { return }
            let spoken = self.lastPartialText.trimmingCharacters(in: .whitespacesAndNewlines)
            // Stop & reset recognition immediately so this transcript NEVER carries over into the next turn!
            self.stopListening()
            guard spoken.count >= 2 else {
                self.restartListeningSoon(delay: 0.25)
                return
            }
            self.handleUtterance(spoken)
        }
    }

    public func handleUtterance(_ text: String) {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        let lower = trimmed.lowercased()
        guard !trimmed.isEmpty else {
            restartListeningSoon(delay: 0.25)
            return
        }

        // Extra safety: drop accidental acoustic echo right after speech ended
        if Date().timeIntervalSince1970 - lastSpokenTime < 0.6 {
            restartListeningSoon(delay: 0.3)
            return
        }

        let store = MITOStateStore.shared
        if store.currentState == .sleeping {
            if wakePhrases.contains(where: { lower.contains($0) }) {
                SumiMotionController.shared.wakeFromBed()
                speak("Hey! I'm awake! What do you need?")
            } else {
                restartListeningSoon(delay: 0.35)
            }
            return
        }

        SumiMotionController.shared.noteConversationActivity()

        if sleepPhrases.contains(where: { lower.contains($0) }) {
            let line = "Okay, good night! Main apna bed le aayi, jab zaroorat ho bas Hey Sumi bolna."
            speak(line) {
                SumiMotionController.shared.enterBedSleep(message: "Sleeping... Tap or say Hey Sumi")
            }
            return
        }

        sendToBackend(trimmed)
    }

    public func sendToBackend(_ text: String) {
        guard !isSendingQuery else { return }
        isSendingQuery = true
        stopListening()
        stopSpeaking()

        DispatchQueue.main.async {
            MITOStateStore.shared.updateState(.thinking, message: "“\(text)”")
            SumiMotionController.shared.noteBackendState(.thinking)
        }

        guard let url = URL(string: "\(backendBaseURL)/api/chat") else {
            isSendingQuery = false
            restartListeningSoon(delay: 0.3)
            return
        }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.timeoutInterval = 25
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try? JSONSerialization.data(withJSONObject: ["text": text, "source": "macos-voice"])

        URLSession.shared.dataTask(with: req) { [weak self] data, _, error in
            guard let self = self else { return }
            self.isSendingQuery = false
            guard error == nil,
                  let data = data,
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let reply = json["reply"] as? String, !reply.isEmpty else {
                let fallback = "Sorry, I couldn't reach my brain server right now. Let's try that again!"
                DispatchQueue.main.async {
                    MITOStateStore.shared.statusMessage = fallback
                    self.speak(fallback)
                }
                return
            }

            let stStr = (json["state"] as? String ?? "speaking").lowercased()
            let nextState = MITOState(rawValue: stStr) ?? .speaking
            let emotion = (json["emotion"] as? String ?? "casual").lowercased()
            let voiceStyle = json["voice_style"] as? [String: Any]
            let rate = Float((voiceStyle?["rate"] as? Double) ?? 0.50)
            let pitch = Float((voiceStyle?["pitch"] as? Double) ?? 1.09)
            let moveToSpot = json["move_to"] as? String
            let moveToRect = json["move_to_rect"] as? [String: Any]

            DispatchQueue.main.async {
                MITOStateStore.shared.isConnected = true
                SumiMotionController.shared.noteConversationActivity()

                // Execute real desktop movement commands immediately!
                if let rect = moveToRect,
                   let x = rect["x"] as? Int,
                   let y = rect["y"] as? Int,
                   let w = rect["w"] as? Int {
                    SumiMotionController.shared.walkToWindowRect(x: CGFloat(x), y: CGFloat(y), width: CGFloat(w), sitOnArrival: nextState == .sitting)
                } else if let spot = moveToSpot {
                    SumiMotionController.shared.walkToNamedSpot(spot, sitOnArrival: nextState == .sitting)
                }

                if nextState == .sleeping {
                    self.speak(reply, emotion: "sleepy", rate: rate, pitch: pitch) {
                        SumiMotionController.shared.enterBedSleep(message: "Sleeping... Tap or say Hey Sumi")
                    }
                } else if nextState == .sitting && moveToRect == nil && moveToSpot == nil {
                    SumiMotionController.shared.triggerSitOnChair(message: reply)
                    self.speak(reply, emotion: emotion, rate: rate, pitch: pitch)
                } else if nextState == .laughing || nextState == .happy {
                    SumiMotionController.shared.triggerLaugh(message: reply)
                    self.speak(reply, emotion: emotion, rate: rate, pitch: pitch)
                } else if nextState == .greeting {
                    SumiMotionController.shared.triggerWave(message: reply)
                    self.speak(reply, emotion: emotion, rate: rate, pitch: pitch)
                } else {
                    self.speak(reply, emotion: emotion, rate: rate, pitch: pitch)
                }
            }
        }.resume()
    }

    public func stopSpeaking() {
        isSpeaking = false
        postSpeechAction = nil
        audioPlayer?.stop()
        audioPlayer = nil
        if synthesizer.isSpeaking {
            synthesizer.stopSpeaking(at: .immediate)
        }
    }

    public func speak(_ text: String, emotion: String = "casual", rate: Float = 0.50, pitch: Float = 1.09, completion: (() -> Void)? = nil) {
        let clean = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !clean.isEmpty else {
            completion?()
            restartListeningSoon(delay: 0.25)
            return
        }

        // CRITICAL: pause microphone BEFORE speaking so she NEVER hears herself or cuts herself off!
        stopListening()
        stopSpeaking()
        isSpeaking = true
        lastVoiceRate = rate
        lastVoicePitch = pitch
        postSpeechAction = completion

        DispatchQueue.main.async {
            MITOStateStore.shared.statusMessage = clean
            MITOStateStore.shared.showBubble = true
            SumiMotionController.shared.noteConversationActivity()
            let cur = MITOStateStore.shared.currentState
            if cur != .sitting && cur != .greeting && cur != .laughing && cur != .walking {
                MITOStateStore.shared.currentState = .speaking
                MITOStateStore.shared.activeSprite = "speak"
            }
        }

        guard let url = URL(string: "\(backendBaseURL)/api/tts") else {
            fallbackNativeSpeak(clean)
            return
        }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.timeoutInterval = 8
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try? JSONSerialization.data(withJSONObject: ["text": clean, "emotion": emotion])

        URLSession.shared.dataTask(with: req) { [weak self] data, resp, _ in
            guard let self = self else { return }
            let mime = (resp as? HTTPURLResponse)?.mimeType ?? ""
            if let data = data, data.count > 2048, mime.contains("audio") {
                DispatchQueue.main.async {
                    guard self.isSpeaking else { return }
                    do {
                        let player = try AVAudioPlayer(data: data)
                        player.delegate = self
                        self.audioPlayer = player
                        if player.play() {
                            return
                        }
                    } catch {
                        print("[SumiVoice] AVAudioPlayer error: \(error)")
                    }
                    self.fallbackNativeSpeak(clean)
                }
            } else {
                DispatchQueue.main.async {
                    guard self.isSpeaking else { return }
                    self.fallbackNativeSpeak(clean)
                }
            }
        }.resume()
    }

    private func fallbackNativeSpeak(_ text: String) {
        let lower = text.lowercased()
        let isHindi = lower.range(of: "[\\u0900-\\u097F]", options: .regularExpression) != nil
            || ["main", "aap", "kaise", "kya", "nahi", "yahin", "bolo", "gayi", "hu", "rahi"].filter({ lower.contains(" \($0) ") || lower.hasPrefix("\($0) ") }).count >= 2

        let utter = AVSpeechUtterance(string: text)
        if isHindi, let lekha = AVSpeechSynthesisVoice(language: "hi-IN") {
            utter.voice = lekha
        } else {
            utter.voice = AVSpeechSynthesisVoice.speechVoices().first(where: {
                $0.language.hasPrefix("en") && ($0.name.contains("Samantha") || $0.name.contains("Ava") || $0.name.contains("Karen") || $0.name.contains("Tessa"))
            }) ?? AVSpeechSynthesisVoice(language: "en-US")
        }
        utter.rate = lastVoiceRate
        utter.pitchMultiplier = lastVoicePitch
        synthesizer.speak(utter)
    }

    private func finishSpeech() {
        let cb = postSpeechAction
        postSpeechAction = nil
        isSpeaking = false
        lastSpokenTime = Date().timeIntervalSince1970

        DispatchQueue.main.async {
            if let cb = cb {
                cb()
            } else if MITOStateStore.shared.currentState == .speaking {
                MITOStateStore.shared.currentState = .idle
                MITOStateStore.shared.activeSprite = "front"
            }
            SumiMotionController.shared.noteConversationActivity()
            // Re-open microphone cleanly after a short acoustic tail so she finishes 100% cleanly & hears you next!
            if self.shouldKeepListening {
                self.restartListeningSoon(delay: 0.45)
            }
        }
    }

    public func audioPlayerDidFinishPlaying(_ player: AVAudioPlayer, successfully flag: Bool) {
        finishSpeech()
    }

    public func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        finishSpeech()
    }
}
