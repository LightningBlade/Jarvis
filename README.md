# Jarvis
 
A Windows desktop assistant that looks at your screen and uses the mouse and keyboard to carry out your requests. It runs on the Groq API with a Qwen vision model.
 
## Features
 
- Type a request and Jarvis works through it in up to 10 steps
- Answers questions and remembers recent answers while it is open
- Scans for installed apps and lets you choose which to authorize
- Blocks requests that mention known games
- Updates from GitHub Releases with the **UPDATE** button
 
## Install
 
Download the latest setup file from [Releases](https://github.com/LightningBlade/Jarvis/releases/latest) and run it.
 
## Set your API key
 
Get a key from [Groq](https://console.groq.com), then run this in PowerShell and restart Jarvis:
 
```powershell
setx GROQ_API_KEY "your_key"
```
 
## Use
 
1. Click **SCAN APPS** and authorize the apps you want.
2. Press **C** to open the chat bar.
3. Type a request, such as `open Notepad and type hello`.
 
To stop Jarvis, move the mouse into the top-left corner of the screen.
 
## Privacy and safety
 
Screenshots of your screen are sent to Groq while Jarvis works, so close anything private first. The app list and game blocking are limited safeguards, not a security boundary. Watch Jarvis while it controls your PC.
 
## Run from source
 
```powershell
pip install pyautogui pillow
python jarvis.py
```
 
## Build
 
Install [Inno Setup 6](https://jrsoftware.org/isinfo.php), then:
 
```powershell
pip install pyinstaller
pyinstaller --onefile --windowed --name Jarvis jarvis.py
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss
```
 
The installer is written to the `Output` folder.
 
Every push to `main` builds and publishes a new release.
 
