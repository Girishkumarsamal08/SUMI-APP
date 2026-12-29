import Foundation

public final class MITOBridgeClient: NSObject {
    public static let shared = MITOBridgeClient()

    private var webSocketTask: URLSessionWebSocketTask?
    private var reconnectWorkItem: DispatchWorkItem?
    private let session: URLSession

    private override init() {
        let cfg = URLSessionConfiguration.default
        cfg.timeoutIntervalForRequest = 15
        self.session = URLSession(configuration: cfg)
        super.init()
    }

    public func connectWebSocket() {
        disconnectWebSocket()
        guard let url = MITOStore.shared.webSocketURL else { return }
        let task = session.webSocketTask(with: url)
        webSocketTask = task
        task.resume()
        receiveLoop()
        DispatchQueue.main.async {
            MITOStore.shared.isConnected = true
        }
    }

    public func disconnectWebSocket() {
        reconnectWorkItem?.cancel()
        webSocketTask?.cancel(with: .goingAway, reason: nil)
        webSocketTask = nil
    }

    private func receiveLoop() {
        webSocketTask?.receive { [weak self] result in
            guard let self = self else { return }
            switch result {
            case .failure:
                DispatchQueue.main.async {
                    MITOStore.shared.isConnected = false
                }
                self.scheduleReconnect()
            case .success(let message):
                if case .string(let text) = message {
                    self.handleIncoming(text)
                }
                self.receiveLoop()
            }
        }
    }

    private func handleIncoming(_ text: String) {
        guard let data = text.data(using: .utf8),
              let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return }
        let type = (json["type"] as? String ?? "").lowercased()
        if type == "state_update" {
            let raw = (json["state"] as? String ?? "").lowercased()
            let label = json["label"] as? String ?? (json["data"] as? [String: Any])?["text"] as? String
            if let mapped = MITOState(rawValue: raw) {
                MITOStore.shared.update(state: mapped, caption: label)
            }
        } else if type == "text_update", let t = json["text"] as? String {
            DispatchQueue.main.async {
                MITOStore.shared.caption = t
            }
        }
    }

    private func scheduleReconnect() {
        reconnectWorkItem?.cancel()
        let work = DispatchWorkItem { [weak self] in
            self?.connectWebSocket()
        }
        reconnectWorkItem = work
        DispatchQueue.main.asyncAfter(deadline: .now() + 3.0, execute: work)
    }

    public func fetchGreeting(wake: Bool = true, completion: @escaping (String) -> Void) {
        guard let base = MITOStore.shared.baseHTTPURL,
              let url = URL(string: "\(base.absoluteString)/api/greeting?wake=\(wake ? "1" : "0")") else {
            completion("Hey! I'm awake and right here on your screen for you.")
            return
        }
        session.dataTask(with: url) { data, _, _ in
            if let data = data,
               let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
               let greeting = json["greeting"] as? String, !greeting.isEmpty {
                DispatchQueue.main.async {
                    MITOStore.shared.isConnected = true
                    completion(greeting)
                }
            } else {
                DispatchQueue.main.async {
                    completion("Hey! I'm awake and right here on your screen. Connect your Mac IP in Services for full AI.")
                }
            }
        }.resume()
    }

    public func sendChat(_ text: String, completion: @escaping (String, MITOState, String) -> Void) {
        guard let base = MITOStore.shared.baseHTTPURL,
              let url = URL(string: "\(base.absoluteString)/api/chat") else {
            completion("Please set your Mac server IP inside Services so I can think for you.", .sad, "error")
            return
        }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try? JSONSerialization.data(withJSONObject: ["text": text, "source": "ios-native"])

        session.dataTask(with: req) { data, _, _ in
            guard let data = data,
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
                DispatchQueue.main.async {
                    MITOStore.shared.isConnected = false
                    completion("I couldn't reach your Mac server right now. Check Wi-Fi and server IP.", .sad, "error")
                }
                return
            }
            let reply = json["reply"] as? String ?? ""
            let stateStr = (json["state"] as? String ?? "speaking").lowercased()
            let action = json["action"] as? String ?? "reply"
            let nextState = MITOState(rawValue: stateStr) ?? .speaking
            DispatchQueue.main.async {
                MITOStore.shared.isConnected = true
                completion(reply, nextState, action)
            }
        }.resume()
    }

    public func sendCommand(_ action: String, completion: @escaping (String?) -> Void = { _ in }) {
        guard let base = MITOStore.shared.baseHTTPURL,
              let url = URL(string: "\(base.absoluteString)/api/command") else {
            completion(nil)
            return
        }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try? JSONSerialization.data(withJSONObject: ["action": action])
        session.dataTask(with: req) { data, _, _ in
            let reply: String?
            if let data = data,
               let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
                reply = json["reply"] as? String
            } else {
                reply = nil
            }
            DispatchQueue.main.async { completion(reply) }
        }.resume()
    }

    public func fetchTTSAudio(for text: String, completion: @escaping (Data?) -> Void) {
        guard let base = MITOStore.shared.baseHTTPURL,
              let url = URL(string: "\(base.absoluteString)/api/tts") else {
            completion(nil)
            return
        }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try? JSONSerialization.data(withJSONObject: ["text": text])
        session.dataTask(with: req) { data, resp, _ in
            let mime = (resp as? HTTPURLResponse)?.mimeType ?? ""
            if let data = data, data.count > 512, mime.contains("audio") {
                completion(data)
            } else {
                completion(nil)
            }
        }.resume()
    }

    public func fetchReminders() {
        guard let base = MITOStore.shared.baseHTTPURL,
              let url = URL(string: "\(base.absoluteString)/api/reminders") else { return }
        session.dataTask(with: url) { data, _, _ in
            guard let data = data,
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let arr = json["reminders"],
                  let arrData = try? JSONSerialization.data(withJSONObject: arr),
                  let items = try? JSONDecoder().decode([ReminderItem].self, from: arrData) else { return }
            DispatchQueue.main.async {
                MITOStore.shared.reminders = items
            }
        }.resume()
    }

    public func addReminder(_ text: String) {
        guard let base = MITOStore.shared.baseHTTPURL,
              let url = URL(string: "\(base.absoluteString)/api/reminders") else { return }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try? JSONSerialization.data(withJSONObject: ["text": text])
        session.dataTask(with: req) { [weak self] _, _, _ in
            self?.fetchReminders()
        }.resume()
    }

    public func toggleReminder(id: String) {
        guard let base = MITOStore.shared.baseHTTPURL,
              let url = URL(string: "\(base.absoluteString)/api/reminders/\(id)") else { return }
        var req = URLRequest(url: url)
        req.httpMethod = "PATCH"
        session.dataTask(with: req) { [weak self] _, _, _ in
            self?.fetchReminders()
        }.resume()
    }
}
