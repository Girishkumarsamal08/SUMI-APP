import AppKit
import Combine
import Foundation

/// Drives Sumi's living 3D toy life on the macOS desktop:
/// - ARM-ONLY waving when saying hello (body stays 100% upright & still!)
/// - Autonomous walking across the entire desktop screen when idle
/// - Rising cozy armchair when sitting/relaxing
/// - Bringing out her cozy bed with breathing blanket & floating Zzz when idle too long or told to sleep
/// - Responsive to live voice/chat states (listening, thinking, speaking, laughing, greeting)
public final class SumiMotionController {
    public static let shared = SumiMotionController()

    private weak var window: NSWindow?
    private var tickTimer: Timer?
    private var animTime: Double = 0

    // Roaming state
    private var isWalkingToTarget = false
    private var sitWhenArrived = false
    private var targetPoint: NSPoint = .zero
    private var idlePauseTimer: Double = 4.0
    private var walkPhaseTimer: Double = 0
    private var walkFrameToggle = false
    private var temporaryActionRemaining: Double = 0
    private var hopTimer: Double = 0

    // Auto-relaxation timers (idle -> sit on chair -> cozy bed sleep!)
    private var lastConversationTime: TimeInterval = Date().timeIntervalSince1970
    private let relaxToChairDelay: Double = 28.0
    private let relaxToBedDelay: Double = 60.0
    private var hasAutoSat = false

    // Bubble auto-hide timer
    private var bubbleRemaining: Double = 4.5
    private var lastBackendStateTime: TimeInterval = 0

    private init() {}

    public func attach(window: NSWindow) {
        self.window = window
        tickTimer?.invalidate()

        let store = MITOStateStore.shared
        store.currentState = .greeting
        store.activeSprite = "wave"
        store.isWavingArm = true
        store.statusMessage = "Hi! I'm Sumi"
        store.showBubble = true
        temporaryActionRemaining = 3.6
        bubbleRemaining = 4.5
        lastConversationTime = Date().timeIntervalSince1970

        // Smooth 20 Hz animation loop (crisp & ultra-lightweight, zero SwiftUI lag!)
        let timer = Timer(timeInterval: 1.0 / 20.0, repeats: true) { [weak self] _ in
            self?.step(dt: 1.0 / 20.0)
        }
        RunLoop.main.add(timer, forMode: .common)
        self.tickTimer = timer
    }

    public func stop() {
        tickTimer?.invalidate()
        tickTimer = nil
    }

    public func noteConversationActivity() {
        lastConversationTime = Date().timeIntervalSince1970
        hasAutoSat = false
    }

    public func enterListeningState() {
        let store = MITOStateStore.shared
        guard store.currentState != .sleeping else { return }
        isWalkingToTarget = false
        temporaryActionRemaining = 0
        store.isWavingArm = false
        store.currentState = .listening
        store.activeSprite = "listen"
        store.facingLeft = false
    }

    public func triggerWave(message: String = "Hello! I'm right here") {
        let store = MITOStateStore.shared
        noteConversationActivity()
        isWalkingToTarget = false
        store.currentState = .greeting
        store.activeSprite = "wave"
        store.isWavingArm = true
        store.facingLeft = false
        store.statusMessage = message
        store.showBubble = true
        temporaryActionRemaining = 3.4
        bubbleRemaining = 4.0
        idlePauseTimer = Double.random(in: 4.0...6.5)
    }

    public func triggerLaugh(message: String = "Haha!") {
        let store = MITOStateStore.shared
        noteConversationActivity()
        isWalkingToTarget = false
        store.isWavingArm = false
        store.currentState = .laughing
        store.activeSprite = "laugh"
        store.facingLeft = false
        store.statusMessage = message
        store.showBubble = true
        temporaryActionRemaining = 2.6
        bubbleRemaining = 3.0
        hopTimer = 0.85
        idlePauseTimer = Double.random(in: 3.5...6.0)
    }

    public func triggerSitOnChair(message: String = "Taking a little seat...") {
        let store = MITOStateStore.shared
        isWalkingToTarget = false
        store.isWavingArm = false
        store.currentState = .sitting
        store.activeSprite = "sit_chair"
        store.facingLeft = false
        store.statusMessage = message
        store.showBubble = true
        temporaryActionRemaining = 14.0
        bubbleRemaining = 3.2
    }

    public func enterBedSleep(message: String = "Sleeping... Tap or say Hey Sumi") {
        let store = MITOStateStore.shared
        isWalkingToTarget = false
        temporaryActionRemaining = 0
        store.isWavingArm = false
        store.currentState = .sleeping
        store.activeSprite = "sleep_bed"
        store.facingLeft = false
        store.statusMessage = message
        store.showBubble = false
    }

    public func wakeFromBed() {
        noteConversationActivity()
        triggerWave(message: "Good to see you! I'm awake!")
    }

    public func walkToNamedSpot(_ spot: String, sitOnArrival: Bool) {
        guard let win = window, let screen = win.screen ?? NSScreen.main else { return }
        let frame = screen.visibleFrame
        let maxX = max(frame.minX + 10, frame.maxX - win.frame.width - 10)
        let maxY = max(frame.minY + 10, frame.maxY - win.frame.height - 10)
        let target: NSPoint
        switch spot.lowercased() {
        case "left": target = NSPoint(x: frame.minX + 24, y: frame.minY + 20)
        case "right": target = NSPoint(x: maxX - 16, y: frame.minY + 20)
        case "top": target = NSPoint(x: frame.midX - win.frame.width / 2, y: maxY - 10)
        case "center": target = NSPoint(x: frame.midX - win.frame.width / 2, y: frame.midY - win.frame.height / 2)
        default: target = NSPoint(x: frame.midX - win.frame.width / 2, y: frame.minY + 14)
        }
        startWalkTo(point: target, sitOnArrival: sitOnArrival)
    }

    public func walkToWindowRect(x: CGFloat, y: CGFloat, width: CGFloat, sitOnArrival: Bool) {
        guard let win = window, let screen = win.screen ?? NSScreen.main else { return }
        let fullH = screen.frame.height
        // AppleScript origin is top-left; AppKit NSWindow origin is bottom-left!
        let nsX = min(max(screen.visibleFrame.minX + 10, x + width * 0.5 - win.frame.width * 0.5),
                      screen.visibleFrame.maxX - win.frame.width - 10)
        let nsY = min(max(screen.visibleFrame.minY + 10, fullH - y - 40),
                      screen.visibleFrame.maxY - win.frame.height - 10)
        startWalkTo(point: NSPoint(x: nsX, y: nsY), sitOnArrival: sitOnArrival)
    }

    private func startWalkTo(point: NSPoint, sitOnArrival: Bool) {
        guard let win = window else { return }
        noteConversationActivity()
        temporaryActionRemaining = 0
        targetPoint = point
        self.sitWhenArrived = sitOnArrival
        isWalkingToTarget = true
        walkPhaseTimer = 0
        walkFrameToggle = true
        let store = MITOStateStore.shared
        store.isWavingArm = false
        store.currentState = .walking
        store.facingLeft = point.x < win.frame.origin.x
        store.activeSprite = "walk_stride"
    }

    public func triggerWalkNow() {
        guard MITOStateStore.shared.currentState != .sleeping else { return }
        noteConversationActivity()
        temporaryActionRemaining = 0
        sitWhenArrived = false
        MITOStateStore.shared.isWavingArm = false
        startRandomWalk()
    }

    public func noteBackendState(_ state: MITOState) {
        lastBackendStateTime = Date().timeIntervalSince1970
        noteConversationActivity()
        if state == .listening || state == .thinking || state == .speaking {
            isWalkingToTarget = false
            temporaryActionRemaining = 0
            MITOStateStore.shared.isWavingArm = false
        } else if state == .sleeping {
            enterBedSleep()
        } else if state == .sitting {
            triggerSitOnChair(message: MITOStateStore.shared.statusMessage)
        } else if state == .greeting || state == .waking {
            triggerWave(message: MITOStateStore.shared.statusMessage)
        } else if state == .happy || state == .laughing {
            triggerLaugh(message: MITOStateStore.shared.statusMessage)
        }
    }

    public func userDroppedSumi() {
        MITOStateStore.shared.isUserDragging = false
        triggerLaugh(message: "Whee!")
    }

    private func startRandomWalk() {
        guard let win = window, let screen = win.screen ?? NSScreen.main else { return }
        let frame = screen.visibleFrame
        let maxW = win.frame.width
        let maxH = win.frame.height

        let minX = frame.minX + 10
        let maxX = max(minX + 20, frame.maxX - maxW - 10)
        let minY = frame.minY + 4
        let maxY = max(minY + 20, frame.maxY - maxH - 20)

        let chosenY: CGFloat
        if Double.random(in: 0...1) < 0.72 {
            chosenY = CGFloat.random(in: minY...(minY + (maxY - minY) * 0.42))
        } else {
            chosenY = CGFloat.random(in: minY...maxY)
        }
        var chosenX = CGFloat.random(in: minX...maxX)
        if abs(chosenX - win.frame.origin.x) < 180 {
            let dir: CGFloat = win.frame.origin.x > frame.midX ? -1 : 1
            chosenX = min(maxX, max(minX, win.frame.origin.x + dir * CGFloat.random(in: 220...480)))
        }

        targetPoint = NSPoint(x: chosenX, y: chosenY)
        isWalkingToTarget = true
        walkPhaseTimer = 0
        walkFrameToggle = true

        let store = MITOStateStore.shared
        store.isWavingArm = false
        store.currentState = .walking
        store.facingLeft = chosenX < win.frame.origin.x
        store.activeSprite = "walk_stride"
    }

    private func performIdleMicroAction() {
        let store = MITOStateStore.shared
        let roll = Double.random(in: 0...1)
        if roll < 0.28 {
            triggerWave(message: "Hi there!")
        } else if roll < 0.46 {
            triggerSitOnChair(message: "Just relaxing here!")
        } else if roll < 0.64 {
            triggerLaugh(message: "Hehe!")
        } else if roll < 0.80 {
            store.isWavingArm = false
            store.currentState = .idle
            store.activeSprite = "back"
            store.facingLeft = false
            temporaryActionRemaining = 2.0
            idlePauseTimer = Double.random(in: 2.0...4.0)
        } else {
            store.isWavingArm = false
            store.currentState = .thinking
            store.activeSprite = "think"
            store.facingLeft = false
            temporaryActionRemaining = 2.4
            idlePauseTimer = Double.random(in: 2.5...4.5)
        }
    }

    private func step(dt: Double) {
        animTime += dt
        let store = MITOStateStore.shared

        // Smoothly animate chair rising/lowering & cozy bed sliding in/out (epsilon-guarded!)
        let wantChair: Double = (store.currentState == .sitting) ? 1.0 : 0.0
        let wantBed: Double = (store.currentState == .sleeping) ? 1.0 : 0.0
        let nextChair = store.chairProgress + (wantChair - store.chairProgress) * min(1.0, dt * 7.0)
        let nextBed = store.bedProgress + (wantBed - store.bedProgress) * min(1.0, dt * 5.0)
        if abs(nextChair - store.chairProgress) > 0.005 {
            store.chairProgress = nextChair
        } else if abs(wantChair - store.chairProgress) > 0.0001 && abs(wantChair - store.chairProgress) <= 0.005 {
            store.chairProgress = wantChair
        }
        if abs(nextBed - store.bedProgress) > 0.005 {
            store.bedProgress = nextBed
        } else if abs(wantBed - store.bedProgress) > 0.0001 && abs(wantBed - store.bedProgress) <= 0.005 {
            store.bedProgress = wantBed
        }

        // Auto-fade transient greeting/laugh bubbles
        if store.showBubble && store.currentState != .speaking && store.currentState != .listening && store.currentState != .thinking {
            bubbleRemaining -= dt
            if bubbleRemaining <= 0 && !store.isHovered {
                store.showBubble = false
            }
        }

        // Playful hop offset (laughing only — waving keeps body rock-steady!)
        var hopY: Double = 0
        if hopTimer > 0 {
            hopTimer = max(0, hopTimer - dt)
            hopY = abs(sin(hopTimer * .pi * 3.0)) * 12.0 * (hopTimer / 0.85)
        }

        // 1. Cozy Bed Sleeping State — real-life breathing blanket & drifting Zzz!
        if store.currentState == .sleeping {
            isWalkingToTarget = false
            store.isWavingArm = false
            store.activeSprite = "sleep_bed"
            store.bobOffset = 0
            store.tiltDegrees = 0
            // Soft slow rhythmic sleep breathing
            store.scaleX = 1.0 + sin(animTime * 1.45) * 0.008
            store.scaleY = 1.0 + sin(animTime * 1.45) * 0.022
            store.zzzPhase = animTime
            return
        }

        // 2. Dragged by mouse
        if store.isUserDragging {
            isWalkingToTarget = false
            store.isWavingArm = false
            store.activeSprite = "laugh"
            store.tiltDegrees = sin(animTime * 10.0) * 5.0
            store.bobOffset = 0
            store.scaleX = 1.02
            store.scaleY = 0.98
            return
        }

        // 3. Auto-relax transition when quiet (no conversation)
        let quietFor = Date().timeIntervalSince1970 - lastConversationTime
        if quietFor >= relaxToBedDelay && store.isRoamingEnabled && store.currentState != .listening && store.currentState != .thinking && store.currentState != .speaking {
            enterBedSleep(message: "Quiet time... taking a cozy nap!")
            return
        }
        if quietFor >= relaxToChairDelay && !hasAutoSat && store.isRoamingEnabled && store.currentState == .idle && !isWalkingToTarget {
            hasAutoSat = true
            triggerSitOnChair(message: "Sitting back and relaxing...")
            return
        }

        // 4. Active conversation states
        let busyWithUser = (store.currentState == .listening || store.currentState == .thinking || store.currentState == .speaking)
            && (Date().timeIntervalSince1970 - max(lastBackendStateTime, lastConversationTime) < 25.0)
        if busyWithUser {
            isWalkingToTarget = false
            store.isWavingArm = false
            switch store.currentState {
            case .listening:
                store.activeSprite = "listen"
                store.bobOffset = sin(animTime * 2.6) * 2.0
                store.tiltDegrees = sin(animTime * 1.8) * 2.2
                store.scaleX = 1.0
                store.scaleY = 1.0
            case .thinking:
                store.activeSprite = "think"
                store.bobOffset = sin(animTime * 1.9) * 1.8
                store.tiltDegrees = sin(animTime * 1.4) * 2.0
                store.scaleX = 1.0
                store.scaleY = 1.0
            case .speaking:
                store.activeSprite = "speak"
                store.bobOffset = abs(sin(animTime * 8.0)) * 3.5
                store.tiltDegrees = sin(animTime * 4.2) * 1.8
                store.scaleX = 1.0 + sin(animTime * 8.0) * 0.012
                store.scaleY = 1.0 - sin(animTime * 8.0) * 0.012
            default:
                break
            }
            return
        }

        // 5. Expressive temporary actions
        if temporaryActionRemaining > 0 {
            temporaryActionRemaining -= dt
            if store.currentState == .greeting || store.activeSprite == "wave" {
                // *** ARM-ONLY WAVING: body stays 100% upright and still! ***
                store.isWavingArm = true
                store.bobOffset = 0
                store.tiltDegrees = 0
                store.scaleX = 1.0
                store.scaleY = 1.0 + sin(animTime * 2.2) * 0.008 // subtle breath only
                store.waveArmAngle = sin(animTime * 9.5) * 16.0  // smooth friendly wrist/forearm wave!
            } else if store.currentState == .sitting {
                store.isWavingArm = false
                store.bobOffset = sin(animTime * 1.8) * 1.2
                store.tiltDegrees = sin(animTime * 1.1) * 1.5
                store.scaleX = 1.0
                store.scaleY = 1.0 + sin(animTime * 1.8) * 0.008
            } else if store.activeSprite == "laugh" {
                store.isWavingArm = false
                store.bobOffset = hopY + abs(sin(animTime * 9.5)) * 5.0
                store.tiltDegrees = sin(animTime * 9.0) * 3.6
                store.scaleX = 1.02 + sin(animTime * 9.5) * 0.018
                store.scaleY = 0.98 - sin(animTime * 9.5) * 0.018
            } else {
                store.isWavingArm = false
                store.bobOffset = sin(animTime * 2.2) * 1.8
                store.tiltDegrees = sin(animTime * 1.5) * 1.5
                store.scaleX = 1.0
                store.scaleY = 1.0
            }
            if temporaryActionRemaining <= 0 {
                store.isWavingArm = false
                store.currentState = .idle
                store.activeSprite = "front"
                store.facingLeft = false
            }
            return
        }

        // 6. Autonomous / commanded walking across desktop
        if isWalkingToTarget, let win = window {
            store.isWavingArm = false
            let origin = win.frame.origin
            let dx = targetPoint.x - origin.x
            let dy = targetPoint.y - origin.y
            let dist = sqrt(dx * dx + dy * dy)
            let speed: CGFloat = sitWhenArrived ? 220.0 : 112.0

            if dist <= 8.0 {
                let shouldSit = sitWhenArrived
                isWalkingToTarget = false
                sitWhenArrived = false
                win.setFrameOrigin(targetPoint)
                if shouldSit {
                    triggerSitOnChair(message: store.statusMessage)
                } else {
                    store.currentState = .idle
                    store.activeSprite = "front"
                    store.facingLeft = false
                    performIdleMicroAction()
                }
            } else {
                let stepDist = min(dist, speed * CGFloat(dt))
                win.setFrameOrigin(NSPoint(
                    x: origin.x + (dx / dist) * stepDist,
                    y: origin.y + (dy / dist) * stepDist
                ))
                store.facingLeft = dx < 0
                walkPhaseTimer += dt
                if walkPhaseTimer >= 0.22 {
                    walkPhaseTimer = 0
                    walkFrameToggle.toggle()
                    store.activeSprite = walkFrameToggle ? "walk_stride" : "side"
                }
                store.bobOffset = abs(sin(animTime * 12.0)) * 4.5
                store.tiltDegrees = store.facingLeft ? -2.8 : 2.8
                store.scaleX = 1.0
                store.scaleY = 1.0 + abs(sin(animTime * 12.0)) * 0.012
            }
            return
        }

        // 7. Gentle idle breathing
        store.isWavingArm = false
        store.activeSprite = "front"
        store.facingLeft = false
        store.bobOffset = sin(animTime * 2.3) * 2.0
        store.tiltDegrees = 0
        store.scaleX = 1.0 + sin(animTime * 2.3) * 0.008
        store.scaleY = 1.0 - sin(animTime * 2.3) * 0.008

        if store.isRoamingEnabled {
            idlePauseTimer -= dt
            if idlePauseTimer <= 0 {
                idlePauseTimer = Double.random(in: 4.5...8.0)
                if Double.random(in: 0...1) < 0.72 {
                    startRandomWalk()
                } else {
                    performIdleMicroAction()
                }
            }
        }
    }
}
