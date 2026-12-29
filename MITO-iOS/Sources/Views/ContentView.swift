import SwiftUI

public struct ContentView: View {
    @ObservedObject private var store = MITOStore.shared
    @State private var showChat = false
    @State private var showServices = false
    @State private var entered = false
    @State private var draftMessage = ""
    @State private var draftReminder = ""

    private var accentColor: Color {
        switch store.state {
        case .listening: return Color(red: 0.30, green: 0.96, blue: 0.66)
        case .thinking: return Color(red: 0.42, green: 0.90, blue: 1.0)
        case .speaking: return Color(red: 1.0, green: 0.43, blue: 0.66)
        case .happy, .greeting, .waking: return Color(red: 1.0, green: 0.56, blue: 0.78)
        case .sleeping: return Color(red: 0.49, green: 0.53, blue: 1.0)
        case .sad, .error: return Color(red: 0.48, green: 0.65, blue: 1.0)
        case .idle: return Color(red: 1.0, green: 0.48, blue: 0.72)
        }
    }

    public init() {}

    public var body: some View {
        ZStack {
            // Ambient OLED backdrop
            LinearGradient(
                colors: [Color(red: 0.06, green: 0.06, blue: 0.12), Color.black],
                startPoint: .top,
                endPoint: .bottom
            )
            .ignoresSafeArea()

            Circle()
                .fill(accentColor.opacity(store.state == .sleeping ? 0.18 : 0.30))
                .frame(width: 340, height: 340)
                .blur(radius: 90)
                .offset(y: 10)
                .animation(.easeInOut(duration: 0.8), value: store.state)

            VStack(spacing: 12) {
                // Top Bar
                HStack {
                    HStack(spacing: 8) {
                        Circle()
                            .fill(store.isConnected ? accentColor : .orange)
                            .frame(width: 8, height: 8)
                        Text(store.state.displayLabel)
                            .font(.system(size: 13, weight: .semibold, design: .rounded))
                            .foregroundColor(.white)
                    }
                    .padding(.horizontal, 14)
                    .padding(.vertical, 8)
                    .background(.ultraThinMaterial, in: Capsule())

                    Spacer()

                    Text(store.state.isAwake ? "☀ Awake" : "☾ Sleep")
                        .font(.system(size: 12, weight: .semibold, design: .rounded))
                        .foregroundColor(.white.opacity(0.8))
                        .padding(.horizontal, 10)
                        .padding(.vertical, 6)
                        .background(Color.white.opacity(0.08), in: Capsule())

                    Button {
                        if store.state.isAwake {
                            VoiceSessionManager.shared.enterSleep()
                        } else {
                            VoiceSessionManager.shared.wakeAndGreet()
                        }
                    } label: {
                        Image(systemName: store.state.isAwake ? "moon.stars.fill" : "sun.max.fill")
                            .foregroundColor(.white)
                            .frame(width: 36, height: 36)
                            .background(.ultraThinMaterial, in: Circle())
                    }
                }
                .padding(.horizontal, 18)

                // Speech Caption Bubble
                VStack(spacing: 6) {
                    Text(store.caption)
                        .font(.system(size: 15, weight: .medium, design: .rounded))
                        .foregroundColor(.white)
                        .multilineTextAlignment(.center)
                        .lineLimit(3)
                        .padding(.horizontal, 16)
                        .padding(.vertical, 10)
                        .background(Color.black.opacity(0.55), in: RoundedRectangle(cornerRadius: 20))
                        .overlay(RoundedRectangle(cornerRadius: 20).stroke(Color.white.opacity(0.12)))

                    if !store.interimTranscript.isEmpty {
                        Text(store.interimTranscript)
                            .font(.system(size: 12, weight: .medium, design: .rounded))
                            .foregroundColor(accentColor)
                    }
                }
                .padding(.horizontal, 16)

                // Full-body Character Stage
                ZStack {
                    CharacterStageView(videoName: store.state.videoName)
                        .opacity(store.state == .sleeping ? 0.22 : 1.0)
                        .scaleEffect(entered ? (store.state == .sleeping ? 0.90 : 1.0) : 0.84)
                        .offset(y: entered ? 0 : 70)
                        .animation(.spring(response: 0.9, dampingFraction: 0.78), value: entered)
                        .animation(.easeInOut(duration: 0.5), value: store.state)

                    if store.state == .sleeping {
                        Button {
                            VoiceSessionManager.shared.wakeAndGreet()
                        } label: {
                            VStack(spacing: 8) {
                                Text("☾")
                                    .font(.system(size: 56))
                                    .foregroundColor(Color(red: 0.72, green: 0.75, blue: 1.0))
                                Text("MITO is sleeping")
                                    .font(.system(size: 21, weight: .bold, design: .rounded))
                                    .foregroundColor(.white)
                                Text("Tap or say “Hey MITO” to wake me")
                                    .font(.system(size: 14, design: .rounded))
                                    .foregroundColor(.white.opacity(0.68))
                            }
                            .padding(24)
                        }
                    }
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)

                // Bottom Service Dock
                HStack(spacing: 24) {
                    Button {
                        MITOBridgeClient.shared.fetchReminders()
                        showServices = true
                    } label: {
                        VStack(spacing: 4) {
                            Image(systemName: "square.grid.2x2.fill").font(.system(size: 20))
                            Text("Services").font(.system(size: 11, weight: .semibold))
                        }
                        .foregroundColor(.white.opacity(0.8))
                        .frame(maxWidth: .infinity)
                    }

                    Button {
                        if !store.state.isAwake {
                            VoiceSessionManager.shared.wakeAndGreet()
                            return
                        }
                        store.isMicEnabled.toggle()
                        if store.isMicEnabled {
                            VoiceSessionManager.shared.startContinuousListening()
                            store.update(state: .listening, caption: "I'm listening…")
                        } else {
                            VoiceSessionManager.shared.stopListening()
                            store.update(state: .idle, caption: "Mic paused. Tap mic or use Chat.")
                        }
                    } label: {
                        Image(systemName: store.isMicEnabled ? "mic.fill" : "mic.slash.fill")
                            .font(.system(size: 26, weight: .semibold))
                            .foregroundColor(.black)
                            .frame(width: 68, height: 68)
                            .background(
                                store.isMicEnabled
                                    ? LinearGradient(colors: [accentColor, .cyan], startPoint: .topLeading, endPoint: .bottomTrailing)
                                    : LinearGradient(colors: [.gray, .gray], startPoint: .topLeading, endPoint: .bottomTrailing),
                                in: Circle()
                            )
                            .shadow(color: accentColor.opacity(store.isMicEnabled ? 0.5 : 0), radius: 16)
                    }

                    Button {
                        showChat = true
                    } label: {
                        VStack(spacing: 4) {
                            Image(systemName: "bubble.left.and.bubble.right.fill").font(.system(size: 20))
                            Text("Chat").font(.system(size: 11, weight: .semibold))
                        }
                        .foregroundColor(.white.opacity(0.8))
                        .frame(maxWidth: .infinity)
                    }
                }
                .padding(.vertical, 12)
                .padding(.horizontal, 16)
                .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: 30))
                .padding(.horizontal, 16)
                .padding(.bottom, 6)
            }
        }
        .preferredColorScheme(.dark)
        .onAppear {
            entered = true
            MITOBridgeClient.shared.connectWebSocket()
            MITOBridgeClient.shared.fetchReminders()
            VoiceSessionManager.shared.wakeAndGreet()
            VoiceSessionManager.shared.requestPermissionsAndStart()
        }
        .sheet(isPresented: $showChat) {
            chatSheet
        }
        .sheet(isPresented: $showServices) {
            servicesSheet
        }
    }

    private var chatSheet: some View {
        NavigationView {
            VStack {
                ScrollView {
                    LazyVStack(spacing: 10) {
                        ForEach(store.messages) { msg in
                            HStack {
                                if msg.isUser { Spacer(minLength: 40) }
                                Text(msg.text)
                                    .font(.system(size: 15, design: .rounded))
                                    .foregroundColor(.white)
                                    .padding(.horizontal, 14)
                                    .padding(.vertical, 10)
                                    .background(msg.isUser ? Color.pink : Color.white.opacity(0.12), in: RoundedRectangle(cornerRadius: 18))
                                if !msg.isUser { Spacer(minLength: 40) }
                            }
                        }
                    }
                    .padding()
                }
                HStack(spacing: 10) {
                    TextField("Ask MITO anything…", text: $draftMessage)
                        .textFieldStyle(.roundedBorder)
                    Button("Send") {
                        let msg = draftMessage.trimmingCharacters(in: .whitespacesAndNewlines)
                        draftMessage = ""
                        guard !msg.isEmpty else { return }
                        VoiceSessionManager.shared.handleUserUtterance(msg)
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(.pink)
                }
                .padding()
            }
            .navigationTitle("Talk to MITO")
            .navigationBarTitleDisplayMode(.inline)
        }
        .preferredColorScheme(.dark)
    }

    private var servicesSheet: some View {
        NavigationView {
            Form {
                Section("Quick Actions") {
                    Button("Greet Me Again") {
                        showServices = false
                        VoiceSessionManager.shared.wakeAndGreet()
                    }
                    Button("What time is it?") {
                        showServices = false
                        VoiceSessionManager.shared.handleUserUtterance("What time is it?")
                    }
                    Button("Check Mac Battery") {
                        showServices = false
                        VoiceSessionManager.shared.handleUserUtterance("Check Mac battery")
                    }
                    Button("Go to Sleep", role: .destructive) {
                        showServices = false
                        VoiceSessionManager.shared.enterSleep()
                    }
                }
                Section("Reminders") {
                    HStack {
                        TextField("Add reminder…", text: $draftReminder)
                        Button("Add") {
                            let r = draftReminder.trimmingCharacters(in: .whitespacesAndNewlines)
                            draftReminder = ""
                            guard !r.isEmpty else { return }
                            MITOBridgeClient.shared.addReminder(r)
                        }
                    }
                    ForEach(store.reminders) { rem in
                        Button {
                            MITOBridgeClient.shared.toggleReminder(id: rem.id)
                        } label: {
                            HStack {
                                Image(systemName: rem.done ? "checkmark.circle.fill" : "circle")
                                    .foregroundColor(rem.done ? .green : .secondary)
                                Text(rem.text)
                                    .strikethrough(rem.done)
                                    .foregroundColor(.primary)
                            }
                        }
                    }
                }
                Section("Mac Backend Server") {
                    TextField("Mac LAN IP (e.g. 192.168.1.10)", text: $store.serverHost)
                        .autocapitalization(.none)
                        .disableAutocorrection(true)
                    Button("Reconnect WebSocket") {
                        MITOBridgeClient.shared.connectWebSocket()
                        MITOBridgeClient.shared.fetchReminders()
                    }
                    Toggle("Voice Replies", isOn: $store.isVoiceOutputEnabled)
                }
            }
            .navigationTitle("Services & Settings")
            .navigationBarTitleDisplayMode(.inline)
        }
        .preferredColorScheme(.dark)
    }
}
