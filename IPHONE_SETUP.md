# MITO on iPhone — Setup & Usage Guide

You now have **two complete ways** to run MITO on your iPhone:

---

## Option A — Use Right Now (Zero Xcode Required): iPhone Web App (PWA)

1. On your Mac, start the MITO server:
   ```bash
   bash run_iphone.sh
   ```
   It prints your exact iPhone URLs, e.g.:
   - HTTP: `http://<YOUR-MAC-IP>:8080`
   - HTTPS (for live microphone on iPhone Safari): `https://<YOUR-MAC-IP>:8443`

2. Connect your iPhone to the **same Wi-Fi** as your Mac.
3. Open **Safari** on your iPhone and visit `http://<YOUR-MAC-IP>:8080`.
   - For **live hands-free microphone** on iOS Safari:
     1. Tap **Services** → **Download MITO-Local-CA.crt** (or open `http://<YOUR-MAC-IP>:8080/mito-lan.crt`).
     2. Install the profile in **Settings → General → VPN & Device Management**.
     3. Enable trust in **Settings → General → About → Certificate Trust Settings → MITO Companion Local**.
     4. Open `https://<YOUR-MAC-IP>:8443`.
4. Tap **Share → Add to Home Screen** in Safari to install **MITO** as a full-screen iPhone app with her icon.
5. Open **MITO** from your Home Screen → tap **Wake MITO & Greet Me**:
   - Her full body rises onto your iPhone screen with a warm greeting & voice.
   - Your iPhone screen **stays awake** (Screen Wake Lock) while she serves you.
   - Say **“go to sleep”**, **“good night”**, **“so jao”**, or tap the moon icon to put her to sleep.
   - Tap her or say **“Hey MITO”** to wake her back up.

---

## Option B — Native iOS App (`MITO-iOS/MITO.xcodeproj`)

> Note: This Mac currently has only Command Line Tools installed (no full `Xcode.app` / `iphoneos` SDK), so a native `.ipa` cannot be compiled until Xcode is installed from the Mac App Store.

Once **Xcode** is installed:
1. Open `MITO-iOS/MITO.xcodeproj` in Xcode (already generated with `xcodegen`).
2. Select your Apple ID team under **Signing & Capabilities**.
3. Plug in your iPhone via USB, select it as the run target, and click **Run (⌘R)**.
4. On your iPhone, open **Services** inside MITO and enter your Mac's Wi-Fi IP address (shown when `run_iphone.sh` starts).
5. Enjoy full native `AVAudioEngine` + `SFSpeechRecognizer` hands-free listening, automatic `isIdleTimerDisabled` screen keep-awake, bundled offline character animations, barge-in, and real-time Mac sync!
