import SwiftUI

@main
struct MITOiOSApp: App {
    init() {
        // Keep the iPhone screen awake while MITO is active (turned off only when told to sleep)
        UIApplication.shared.isIdleTimerDisabled = true
    }

    var body: some Scene {
        WindowGroup {
            ContentView()
                .onAppear {
                    UIApplication.shared.isIdleTimerDisabled = MITOStore.shared.state.isAwake
                }
        }
    }
}
