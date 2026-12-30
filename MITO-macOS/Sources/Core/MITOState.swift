import Foundation
import Combine

public enum MITOState: String, Codable, CaseIterable {
    case sleeping = "sleeping"
    case waking = "waking"
    case greeting = "greeting"
    case happy = "happy"
    case laughing = "laughing"
    case idle = "idle"
    case walking = "walking"
    case sitting = "sitting"
    case listening = "listening"
    case thinking = "thinking"
    case speaking = "speaking"
    case sad = "sad"
    case error = "error"

    public var displayName: String {
        switch self {
        case .sleeping: return "Sleeping"
        case .waking: return "Waking up..."
        case .greeting: return "Hello!"
        case .happy: return "Smiling"
        case .laughing: return "Haha!"
        case .idle: return "Sumi"
        case .walking: return "Walking..."
        case .sitting: return "Relaxing"
        case .listening: return "Listening..."
        case .thinking: return "Thinking..."
        case .speaking: return "Speaking..."
        case .sad: return "Hmm..."
        case .error: return "Reconnecting..."
        }
    }
}

public class MITOStateStore: ObservableObject {
    @Published public var currentState: MITOState = .greeting
    @Published public var activeSprite: String = "wave"
    @Published public var facingLeft: Bool = false
    @Published public var statusMessage: String = "Hi! I'm Sumi"
    @Published public var showBubble: Bool = true
    @Published public var isConnected: Bool = false
    @Published public var isMicListening: Bool = false
    @Published public var isMicEnabled: Bool = true
    @Published public var isVisible: Bool = true
    @Published public var isHovered: Bool = false
    @Published public var isRoamingEnabled: Bool = true
    @Published public var isUserDragging: Bool = false

    // Subtle 3D-toy animation channels driven by SumiMotionController
    @Published public var bobOffset: Double = 0
    @Published public var tiltDegrees: Double = 0
    @Published public var waveArmAngle: Double = 0      // ONLY her waving forearm rotates!
    @Published public var isWavingArm: Bool = false
    @Published public var chairProgress: Double = 0     // 0 = hidden, 1 = chair fully risen under her
    @Published public var bedProgress: Double = 0       // 0 = standing, 1 = cozy bed brought out & asleep
    @Published public var scaleX: Double = 1.0
    @Published public var scaleY: Double = 1.0
    @Published public var zzzPhase: Double = 0

    public static let shared = MITOStateStore()

    private init() {}

    public func updateState(_ newState: MITOState, message: String? = nil) {
        DispatchQueue.main.async {
            self.currentState = newState
            self.isVisible = true
            if let msg = message, !msg.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                self.statusMessage = msg
                self.showBubble = true
            }
            self.isWavingArm = (newState == .greeting || newState == .waking)
            switch newState {
            case .sleeping:
                self.activeSprite = "sleep_bed"
                self.facingLeft = false
            case .waking, .greeting:
                self.activeSprite = "wave"
                self.facingLeft = false
                self.showBubble = true
            case .happy, .laughing:
                self.activeSprite = "laugh"
                self.facingLeft = false
            case .sitting:
                self.activeSprite = "sit_chair"
                self.facingLeft = false
            case .listening:
                self.activeSprite = "listen"
                self.facingLeft = false
            case .thinking:
                self.activeSprite = "think"
                self.facingLeft = false
            case .speaking:
                self.activeSprite = "speak"
                self.facingLeft = false
            case .walking:
                break
            case .sad, .error:
                self.activeSprite = "think"
                self.facingLeft = false
            case .idle:
                self.activeSprite = "front"
                self.facingLeft = false
            }
        }
    }
}
