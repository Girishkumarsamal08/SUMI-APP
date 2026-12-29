import SwiftUI
import AppKit

struct ContentView: View {
    @ObservedObject var stateStore = MITOStateStore.shared

    private var formattedStatusText: String {
        let msg = stateStore.statusMessage.trimmingCharacters(in: .whitespacesAndNewlines)
        let alnum = msg.unicodeScalars.filter { CharacterSet.alphanumerics.contains($0) }.count
        return alnum > 0 ? msg : ""
    }

    private var shouldShowPill: Bool {
        if formattedStatusText.isEmpty { return false }
        return stateStore.showBubble
            || stateStore.isHovered
            || stateStore.currentState == .speaking
            || stateStore.currentState == .listening
            || stateStore.currentState == .thinking
    }

    private var indicatorColor: Color {
        if stateStore.isMicListening && stateStore.currentState != .sleeping {
            return Color(red: 0.30, green: 0.96, blue: 0.65) // live green mic!
        }
        switch stateStore.currentState {
        case .listening: return Color(red: 0.30, green: 0.96, blue: 0.65)
        case .thinking: return Color(red: 0.45, green: 0.88, blue: 1.0)
        case .speaking: return Color(red: 1.0, green: 0.48, blue: 0.72)
        case .laughing, .happy, .greeting, .waking: return Color(red: 1.0, green: 0.76, blue: 0.42)
        case .sleeping: return Color(red: 0.66, green: 0.72, blue: 1.0)
        default: return Color(red: 1.0, green: 0.62, blue: 0.78)
        }
    }

    var body: some View {
        ZStack(alignment: .bottom) {
            Color.clear

            VStack(spacing: 2) {
                if shouldShowPill {
                    HStack(spacing: 6) {
                        Circle()
                            .fill(indicatorColor)
                            .frame(width: 6, height: 6)

                        Text(formattedStatusText)
                            .font(.system(size: 11.5, weight: .semibold, design: .rounded))
                            .foregroundColor(.white)
                            .multilineTextAlignment(.center)
                            .lineLimit(3)
                    }
                    .padding(.horizontal, 11)
                    .padding(.vertical, 5)
                    .background(
                        Capsule()
                            .fill(Color(red: 0.08, green: 0.08, blue: 0.14).opacity(0.86))
                            .overlay(Capsule().stroke(Color.white.opacity(0.18), lineWidth: 0.8))
                            .shadow(color: Color.black.opacity(0.32), radius: 5, x: 0, y: 2)
                    )
                    .padding(.horizontal, 8)
                    .transition(.opacity.combined(with: .scale))
                }

                Spacer(minLength: 0)

                CharacterView()
                    .contentShape(Rectangle())
                    .onTapGesture(count: 2) {
                        let line = "Haha, that tickles!"
                        SumiMotionController.shared.triggerLaugh(message: line)
                        SumiVoiceEngine.shared.speak(line)
                    }
                    .onTapGesture(count: 1) {
                        if stateStore.currentState == .sleeping {
                            SumiMotionController.shared.wakeFromBed()
                            SumiVoiceEngine.shared.speak("Hey! I'm awake! What do you need?")
                        } else {
                            let line = "Hi! I'm listening to you."
                            SumiMotionController.shared.triggerWave(message: line)
                            SumiVoiceEngine.shared.speak(line)
                        }
                    }
            }
        }
        .frame(width: 256, height: 312)
        .background(Color.clear)
        .onHover { hovering in
            withAnimation(.easeInOut(duration: 0.18)) {
                stateStore.isHovered = hovering
            }
        }
    }
}
