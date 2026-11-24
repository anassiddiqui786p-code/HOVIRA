# HOVIRA — Complete Setup & Sharing Guide

This folder contains everything needed to run **HOVIRA: Control Beyond Touch** on any Windows PC and Android phone. **No Android Studio is needed.**

---

## 📦 For Someone Receiving This Folder

### Step 1: Set Up the Windows PC (Takes 1 Minute)
1. Open this `Hovira` folder.
2. Double-click **`Setup_Hovira_On_PC.bat`**.
3. It will automatically:
   - Check and configure Python.
   - Install dependencies (`pip install -r requirements.txt`).
   - Create a **`HOVIRA.bat`** shortcut directly on their Windows Desktop.
   - Display their PC's local Wi-Fi IP address (e.g. `192.168.1.15` or `10.x.x.x`).

---

### Step 2: Install the App on Android (No Android Studio Needed!)

Choose whichever method is easiest:

#### Method A: Direct File Share (Easiest — No PC Needed)
1. Send **`Hovira_Android.apk`** (located right in this root folder) to the phone via:
   - **WhatsApp / Telegram** (send as document/file)
   - **Google Drive**
   - **Nearby Share / Quick Share**
   - **USB Cable** (drag & drop to phone's `Downloads` folder)
2. On the phone, open **Files** or **Downloads**.
3. Tap **`Hovira_Android.apk`** $\to$ tap **Install**.
   *(If prompted "Install unknown apps", tap Settings $\to$ toggle "Allow from this source").*
4. Done! The app is installed and ready to open.

#### Method B: 1-Click USB Installer from PC
1. Connect the phone to the PC with a USB cable (with USB debugging turned on).
2. Double-click **`Install_To_Phone.bat`** in this folder.
3. It will automatically install and launch the app on the phone!

---

## 🎮 How to Use HOVIRA

1. **Start the PC Receiver:**
   - Double-click **`HOVIRA.bat`** on the Windows Desktop.
   - A window opens: `[HOVIRA ENGINE] ONLINE! Dual UDP + TCP listener active.`
2. **Start the Phone App:**
   - Open **HOVIRA** on the phone.
   - Confirm the PC Wi-Fi IP matches what `Setup_Hovira_On_PC.bat` showed.
   - Tap **Start Tracking**.
3. **Move and Gesture:**
   - Point your index finger to move the cursor.
   - Air-tap (dip index finger down and up) or pinch to left-click.
   - 2 fingers to scroll, 3 fingers to fast scroll.
   - Pinch and hold to drag & drop.
   - Clench a fist to emergency stop.

---

## 📱 Background / Minimized Picture-in-Picture (PiP) Mode

- While tracking is active (**Start Tracking** is on), simply **swipe up to go Home or switch to any other app**.
- HOVIRA automatically shrinks into a smooth, tiny **floating mini-window (PiP)** in the corner of your phone!
- The camera, MediaPipe hand tracking, and 60 FPS streaming **continue running in the background** without stopping, allowing you to use your phone normally while controlling your PC!
- Tap the floating mini-window anytime to expand back to full screen.

---

## 📖 Gesture Tutorial & Live Animations

- In the phone app, tap the **📖 Gesture Guide** tab.
- At the top, you will see the **Interactive Animated Gesture Showcase**.
- Tap **any gesture card** below to watch a real-time 60 FPS animation demonstrating the hand pose, movement velocity, and click effects!
