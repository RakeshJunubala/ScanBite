# ScanBite Android owner check

Use an Android phone with a compatible Expo Go, a USB cable and a trusted Wi-Fi network shared with the laptop. Allow USB debugging for this laptop only if you trust it. Use a fictional profile. These steps keep the review API bound to the laptop's loopback address. The phone uses Wi-Fi for Expo and USB forwarding for the API. Phase 1C uses separate files and ports.

## 1. Start the disposable backend

In PowerShell from the ScanBite repository root, run the following. The pre-existing disposable snapshot must be present. Never substitute the maintained database. The lab reads the snapshot into memory and disables external lookup and seeding.

```powershell
Set-Location backend
$env:DATABASE_PATH = ':memory:'
$env:OFF_ENABLED = 'false'
$env:SEED_SAMPLES = 'false'
.\.venv\Scripts\python.exe -m scripts.recommendation_lab ../outputs/phase2b4b/recommendations.db --port 8025 --minimum 5
```

Leave that window running. In a second PowerShell at the repository root, check the IPv4 address on the connected Wi-Fi adapter and the local health response.

```powershell
Get-NetIPConfiguration | Where-Object IPv4DefaultGateway | Select-Object InterfaceAlias, IPv4Address
Invoke-RestMethod http://127.0.0.1:8025/health
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
& $adb devices
```

Connect the phone, unlock it and accept its debugging prompt. Replace PHONE_SERIAL with the phone's listed serial, excluding any emulator. Confirm the phone shows as device. Then run the following.

```powershell
$phone = 'PHONE_SERIAL'
& $adb -s $phone reverse tcp:8025 tcp:8025
```

Open **http://127.0.0.1:8025/health** in Chrome on the phone. Expect status ok, 930 products and the pilot-1 rating marker. If it fails, recheck the serial, cable, desktop health and reverse rule. A laptop Wi-Fi URL for this API will not work because the lab is local only.

## 2. Start the mobile review

In the second window run the following. Scan the Expo QR code with Expo Go. Check that the QR host matches the Wi-Fi IPv4 address. If Metro picks a VPN adapter, set `$env:REACT_NATIVE_PACKAGER_HOSTNAME` to the Wi-Fi IPv4 address and restart Expo.

```powershell
Set-Location mobile
$env:EXPO_PUBLIC_API_URL = 'http://127.0.0.1:8025'
$env:EXPO_PUBLIC_DEMO_MODE = 'false'
$env:EXPO_PUBLIC_RECOMMENDATIONS = '1.0.0'
$env:EXPO_PUBLIC_DECLARATION_REVIEW = 'false'
$env:EXPO_PUBLIC_RATING_REVIEW = 'off'
$env:EXPO_PUBLIC_DIET_REVIEW = 'off'
$env:EXPO_PUBLIC_ALLERGEN_REVIEW = 'off'
$env:EXPO_PUBLIC_WARNING_REVIEW = 'off'
npm.cmd run start -- --lan --port 8106
```

## 3. Walk through the app

1. Skip setup or choose fictional alerts. Open Scan. Deny permission once and verify manual entry. Allow the camera when prompted or use Android Settings → Apps → Expo Go → Permissions → Camera.
2. Scan a physical packaged item in good light. Check the frame, torch and single lookup while holding the barcode steady. Verify identity against the pack. If absent, note the barcode and message.
3. Type 8901063004139 for a known example. Check the rating, alerts and measured highs. Expand nutrition, ingredients and evidence. Compare sugar and sodium against the direct match. Check alternative details, trade-offs and Android Back.
4. Search for cookie. Try barcode 8901030872693 for missing sugar and browse-only results. Confirm no relative rating gain is shown. Try 12345670 for a catalogue miss.
5. Change a fictional preference. Close and reopen Expo Go. Check Profile and History. Confirm long labels remain readable with larger text.
6. Stop the backend with Ctrl+C while leaving Metro running. Try another lookup. Expect a connection error. Restart the same backend, then tap Try again. Switching off Wi-Fi alone will not interrupt the USB API.
7. Record phone model, Android and Expo versions, product code, expected and actual result and any clipped controls. Exclude real health selections, device identifiers and history from shared screenshots.

Stop both sessions with Ctrl+C. In the second window run `& $adb -s $phone reverse --remove tcp:8025`. Remove debugging authorization when finished. No owner sign-off or Phase 1C closure is implied.
