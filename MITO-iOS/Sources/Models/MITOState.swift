import Foundation
import Combine

public enum MITOState: String, Codable, CaseIterable {
    case sleeping
    case waking
    case greeting
    case idle
    case listening
    case thinking
    case speaking
    case happy
    case sad
    case error

    public var videoName: String {
        switch self {
        case .sleeping, .idle: return "Idle"
        case .waking, .greeting, .happy: return "Happy"
        case .listening: return "Listening"
        case .thinking: return "Thinking"
        case .speaking: return "Speaking"
        case .sad, .error: return "Sad"
        }
    }

    public var displayLabel: String {
        switch self {
        case .sleeping: return "Sleeping"
        case .waking: return "Waking up…"
        case .greeting: return "Hey there!"
        case .idle: return "Listening for you"
        case .listening: return "Listening…"
        case .thinking: return "Thinking…"
        case .speaking: return "Speaking…"
        case .happy: return "Happy"
        case .sad: return "Hmm…"
        case .error: return "Reconnecting…"
        }
    }

    public var isAwake: Bool {
        self != .sleeping
    }
}

public struct ChatEntry: Identifiable, Codable {
    public let id: UUID
    public let isUser: Bool
    public let text: String
    public let date: Date

    public init(id: UUID = UUID(), isUser: Bool, text: String, date: Date = Date()) {
        self.id = id
        self.isUser = isUser
        self.text = text
        self.date = date
    }
}

public struct ReminderItem: Identifiable, Codable {
    public let id: String
    public var text: String
    public var due: String?
    public var done: Bool
}

public final class MITOStore: ObservableObject {
    public static let shared = MITOStore()

    @Published public var state: MITOState = .greeting
    @Published public var caption: String = "Waking up for you…"
    @Published public var interimTranscript: String = ""
    @Published public var isConnected: Bool = false
    @Published public var isMicEnabled: Bool = true
    @Published public var isVoiceOutputEnabled: Bool = true
    @Published public var messages: [ChatEntry] = []
    @Published public var reminders: [ReminderItem] = []

    @Published public var serverHost: String {
        didSet {
            UserDefaults.standard.set(serverHost, forKey: "mito.serverHost")
        }
    }

    private init() {
        self.serverHost = UserDefaults.standard.string(forKey: "mito.serverHost") ?? "192.168.1.10"
    }

    public var baseHTTPURL: URL? {
        let host = serverHost.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !host.isEmpty else { return nil }
        if host.hasPrefix("http://") || host.hasPrefix("https://") {
            return URL(string: host)
        }
        return URL(string: "http://\(host):8080")
    }

    public var webSocketURL: URL? {
        let host = serverHost.trimmingCharacters(in: .whitespacesAndNewlines)
            .replacingOccurrences(of: "http://", with: "")
            .replacingOccurrences(of: "https://", with: "")
            .split(separator: ":").first.map(String.init) ?? ""
        guard !host.isEmpty else { return nil }
        return URL(string: "ws://\(host):8765")
    }

    public func update(state newState: MITOState, caption newCaption: String? = nil) {
        DispatchQueue.main.async {
            self.state = newState
            if let text = newCaption, !text.isEmpty {
                self.caption = text
            }
        }
    }

    public func addMessage(isUser: Bool, text: String) {
        let clean = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !clean.isEmpty else { return }
        DispatchQueue.main.async {
            self.messages.append(ChatEntry(isUser: isUser, text: clean))
        }
    }
}
