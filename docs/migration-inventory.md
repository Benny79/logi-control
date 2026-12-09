# Windows to CachyOS migration inventory

Snapshot taken on the old Windows install (Dec 2026) by Claude. Plain-text export of the Claude Doc, kept here so Claude Code can use it.
Tables are flattened: cells are separated by ` | `. No BitLocker keys or serial numbers are stored in this file.

Windows to CachyOS migration inventory
 ·
Bottom line
Your PC is a good fit for CachyOS: the Ryzen 7 5800X, ASUS TUF B550-PLUS, RTX 3060 Ti, Realtek 2.5GbE and Samsung NVMe drives all have mainstream Linux support. Three things need a decision before you wipe or dual-boot:
Every drive is BitLocker-encrypted. C:, E:, F:, G: and H: all report FullyEncrypted. Linux can read them only with each drive's 48-digit recovery key, so retrieve all five from your Microsoft account (account.microsoft.com/devices/recoverykey) before touching partitions. Changing Secure Boot or boot order can also push Windows into recovery mode.

League of Legends will not run on Linux. It is installed (36.6 GB) with Riot Vanguard, and Vanguard anti-cheat does not work on Linux.

Overwolf apps, Logitech G HUB and ASUS Armoury Crate have no Linux versions. Replacements are in the app table below.

The rest of the stack (Steam library, Chrome, Discord, DaVinci Resolve, Bambu Studio, Git, Python, Node, Java, Android tools) runs natively or through Proton, with caveats in the sections below.
Hardware and Linux compatibility
Nothing in this machine is a known Linux problem. The one tuning note: your RAM runs at 2133 MHz, which is DDR4's base speed, so if the kit is rated faster, XMP/DOCP is off in the BIOS.
Part
 | Found on this PC
 | On CachyOS

CPU
 | AMD Ryzen 7 5800X, 8 cores / 16 threads
 | Fully supported

Motherboard
 | ASUS TUF GAMING B550-PLUS, BIOS 1401 (Dec 2020)
 | Works; BIOS update is optional and can be done from EZ Flash without Windows

GPU
 | NVIDIA GeForce RTX 3060 Ti
 | Supported through NVIDIA's driver, which the CachyOS installer offers; Wayland works but check games case by case

RAM
 | 2 x 16 GB, configured at 2133 MHz
 | Fine; enable XMP/DOCP in the BIOS if the kit supports it

Ethernet
 | Realtek PCIe 2.5GbE
 | Supported by the kernel's Realtek driver

Bluetooth
 | Realtek Bluetooth 5.4 adapter
 | Generally works through BlueZ

Wi-Fi
 | None detected
 | Wired only, so no Wi-Fi driver issues

Audio
 | Onboard HD audio, NVIDIA HDMI audio, Logitech PRO X 2 LIGHTSPEED headset
 | All play audio; G HUB's extra features do not carry over (see peripherals)

Firmware
 | UEFI, Secure Boot on, TPM present
 | CachyOS installs with Secure Boot off by default; it can be signed with sbctl later

Disks, BitLocker and a safe install plan
The safest route is to install CachyOS on the empty E: drive and leave Windows untouched. All five volumes are BitLocker-encrypted (XtsAes128), so reading any of them from Linux needs that volume's recovery key.
Drive
 | Physical disk
 | Size / free
 | What is on it

C:
 | Samsung 990 EVO Plus 2 TB NVMe
 | 543 GB / 199 GB
 | Windows, installed apps, EFI partition

H: (Steam-NVME)
 | Same Samsung 2 TB disk
 | 1,319 GB / 1,067 GB
 | Steam library, ModOrganizer

G: (Games-NVME)
 | Samsung 970 EVO 1 TB NVMe
 | 932 GB / 743 GB
 | Battle.net, Riot Games, War Thunder, Overwolf, Xbox games

F:
 | PNY CS900 120 GB SATA SSD
 | 112 GB / 78 GB
 | 3D Printing, Backup, MediaSorter Removed

E:
 | SanDisk 1 TB SATA SSD (MBR)
 | 932 GB / 931 GB
 | Nothing but system folders

Get all five BitLocker recovery keys from account.microsoft.com/devices/recoverykey and store them off this PC.

Install CachyOS to the E: drive, picking it as the target disk and booting between systems from the BIOS boot menu. The installer repartitions the whole target disk, so double-check the drive size before confirming. Windows and its boot files are not touched.

Unlock Windows drives from Linux with the recovery key when you need files (KDE's file manager can do this). Treat them as read-mostly.

Do not run Steam games from an NTFS drive. Proton is unreliable on NTFS, so plan to move the library to an ext4 or btrfs drive. The 1 TB G: or the 1.3 TB H: area are the natural homes once their data is copied off.

Cloud data is already off-box: OneDrive (48 GB) and Google Drive (mounted as D:).

App-by-app: what runs, what needs a replacement
Of roughly 100 installed programs, about half are games or Windows plumbing. The tables below sort the rest by what you will do on CachyOS. Install commands are not listed because package names change; everything marked native is in the Arch repos, the AUR, or Flathub.
Runs natively
Windows app
 | On CachyOS
 | Migrate?

Steam
 | Native client

Google Chrome, Microsoft Edge
 | Native builds (AUR), or use Firefox/Chromium

Discord
 | Native or Flatpak; Vesktop is the usual pick for screen-share audio

Git, Python 3.12, Node.js, uv, Temurin JDK 17, Tesseract-OCR
 | In the repos

Claude Code
 | Runs on Linux from the terminal

Android Studio, Android platform-tools (adb, fastboot)
 | Native; adb/fastboot are in the android-tools package

Bambu Studio, LycheeSlicer
 | Native Linux builds (AppImage, Flatpak or AUR)

balenaEtcher
 | Native AppImage, or KDE ISO Image Writer / dd

PuTTY
 | In the repos, though plain ssh is built in

Godot (found in AppData), RustDesk (found in AppData)
 | Native

CKAN (found in AppData, a Kerbal Space Program mod manager)
 | Native on Linux

War Thunder (Gaijin launcher)
 | Has a native Linux client; some players report crashes after updates, so keep Proton as a fallback

DaVinci Resolve 21 and Blackmagic RAW components
 | Linux version exists, with limits below the table

DaVinci Resolve limits on Linux: the free edition has only partial H.264/H.265 support and no AAC audio (NixOS wiki), and Studio still cannot decode AAC (Blackmagic forum). Phone and screen-recorder clips need transcoding to an edit-friendly format with ffmpeg first. I could not confirm whether you own Studio, and I could not verify support for your DaVinci Resolve control panels.
Runs through Wine or Proton
Windows app
 | On CachyOS
 | Migrate?

Battle.net (Overwatch, StarCraft II, Hearthstone)
 | Works through Lutris or Steam's Proton; the launcher breaks now and then after updates (GamingOnLinux guide)

Ubisoft Connect
 | Via Lutris or Bottles; expect some tinkering

Mod Organizer 2 (on H:)
 | Runs under Wine with community installers; Vortex is the other option

Xbox app and Game Pass titles (G:\XboxGames)
 | Not supported; for titles you own on Steam, play them there. I could not list what is in that folder

Needs a replacement
Windows app
 | Use instead
 | Migrate?

OneDrive (48 GB synced)
 | onedrive (abraunegg client) or rclone

Google Drive for desktop
 | rclone mount, or the paid Insync client

WhatsApp Desktop
 | web.whatsapp.com, or the ZapZap wrapper

Claude desktop app
 | claude.ai in a browser plus Claude Code; check whether a Linux build exists by then

Logitech G HUB
 | Piper (mouse DPI and buttons), Solaar (receiver, battery, pairing), OpenRGB (lighting); see peripherals

ASUS Armoury Crate, AURA Sync, ROG Live Service, GameSDK Service
 | OpenRGB for lighting; CoolerControl or fancontrol for fan curves

NVIDIA App, NVIDIA Control Panel, FrameView
 | nvidia-settings, MangoHud for an FPS overlay, OBS for recording

StartAllBack
 | Not needed; KDE Plasma has its own start menu

Task Manager TMOG
 | KDE System Monitor or btop

Microsoft Photos, Paint, Sticky Notes, Snipping Tool
 | Gwenview, KolourPaint, KNotes, Spectacle

Phone Link
 | KDE Connect

XpdfReader
 | Okular

Canon TS6400 and LBP6230 printers, Canon scan utilities
 | CUPS with driverless IPP for the TS6400 over the network (usually works); the LBP6230 needs Canon's CAPT driver from the AUR and is the fiddly one; scanning through SANE

Overwolf (Firestone, MetaTFT apps)
 | No Linux version; use the stats websites in a browser

Will not run
Windows app
 | Why
 | Migrate?

League of Legends, Riot Client, Riot Vanguard
 | Vanguard kernel anti-cheat does not support Linux, and Riot has said it will not (GamingOnLinux). Keep Windows around for it, or switch to Dota 2, which is native

Elytra Anti-Cheat Framework
 | Installed for WARDOGS; see games

UsbDk Runtime, Visual C++ redistributables, .NET runtime, GameInput, PhysX
 | Windows plumbing; Proton supplies what games need

Star Wars Genesis Setup
 | I do not recognize this installer; tell me what it is and I will check

Games and anti-cheat
Two games are blocked today (WARDOGS by its anti-cheat, League of Legends by Vanguard), one is brand new and mixed (Dawn of War IV), and most of the rest are unverified. Your Steam library has 19 entries on H:\Steam, plus the Battle.net, Riot, Gaijin and Ubisoft launchers. Easy Anti-Cheat, BattlEye and Vanguard are all installed; Proton supports the first two only when a game's developer enables it.
Game
 | Size
 | Verdict on Linux
 | Migrate?

Warhammer 40,000: Dawn of War IV
 | 97.8 GB
 | Early report says it runs out of the box on Proton, though Valve rates it SteamOS Unsupported and the tester saw a framerate collapse on the results screen. That test used an AMD GPU, not your NVIDIA card

WARDOGS (and Playtest)
 | 50.7 GB
 | Broken: its Elytra anti-cheat blocks Linux (GamingOnLinux, bo3.gg); the developers say Proton support may come later

Icarus
 | 50.9 GB
 | ProtonDB reports mostly say it works, including multiplayer; some needed Proton Experimental

Mechabellum
 | 15.7 GB
 | Unverified; check ProtonDB app 669330

War Thunder
 | 15.4 GB
 | Native Linux client

Overwatch, StarCraft II, Hearthstone
 | Battle.net
 | Run through Battle.net under Lutris or Proton

League of Legends
 | 36.6 GB
 | Will not run (Vanguard)

Warhammer Survivors, City20, Dimraeth, No Man's Home, Defilade Demo, The Last Starship, Dungeon Settlers, Ruins To Fortress, Legionbound, Kibo to Yume, No Asteroids, KILLDOZER SIMULATOR, Game About Botting in an MMORPG Demo
 | 0.3 to 4.3 GB each
 | Unverified; small indie titles usually run under Proton, but check ProtonDB by Steam app ID before relying on them

The Binding of Isaac (original, app 113200)
 | Under 0.1 GB
 | Unverified; check ProtonDB

To look any title up: protondb.com/app/&lt;Steam app ID&gt;. For anti-cheat specifically, check GamingOnLinux's anti-cheat compatibility page before you uninstall Windows. Project Zomboid's save folder (Zomboid, 46,985 files) is also on this PC; Project Zomboid is available natively on Linux, but I did not verify that your saves transfer.
Dev tools, repos and your own Windows apps
Your toolchain moves over cleanly: Git 2.56, Python 3.12, Node 26, Temurin JDK 17, .NET, uv, adb and fastboot all exist on Linux. WSL, Docker and VS Code were not found. Two things need attention before you wipe: one repo has unsaved work and one has no remote.
Repo on this PC
 | Remote
 | Status
 | Migrate?

Documents\project-codex
 | Benny79/project-codex
 | 2 uncommitted files; commit and push these

Downloads\RedClicker\redclicker
 | None
 | Local only, 0 uncommitted; probably a duplicate of the pushed copy below, but confirm before deleting

RedClicker
 | Benny79/redclicker
 | Clean and pushed

FireTvToolkit
 | Benny79/Firetv-toolkit
 | Clean and pushed

OneDrive\Documents\warhammer-sniper
 | Benny79/warhhammersniper
 | Clean and pushed

Desktop\media-sorter-main
 | Benny79/media-sorter
 | Clean and pushed

system-inventory
 | Benny79/system-inventory
 | Clean and pushed

The Python packages installed (PySide6, PyAutoGUI, pynput, mss, OpenCV, pytesseract) suggest screen-automation and GUI tools. Qt apps run fine on Linux, but PyAutoGUI and pynput-style input control and screen capture are restricted under Wayland, which is CachyOS's default KDE session. If a tool depends on them, log in to the X11 session or plan to port the input layer.
Your Windows-specific projects will need porting rather than just reinstalling:
AudioToggle (Windows tray app that switches audio output between the headset and speakers): on Linux the same job is done with wpctl/pactl on PipeWire.

Fire TV Toolkit: adb works on Linux unchanged; the PowerShell launcher runs under PowerShell 7 for Linux or needs a shell rewrite.

Media Sorter (scans photos, videos and 3D models, finds duplicates): needs a Linux build or a rewrite of its Windows-specific parts.

This inventory repo has a linux/ folder reserved so the same checks can be run after the move.
Peripherals and printers
Every device you use will work as a basic device; what you lose is the vendor software that configures them. I could not confirm per-model support for the Logitech items below, so check each tool's supported-device list.
Device
 | Works on Linux
 | Configuration tool to try

Logitech G915 keyboard
 | As a normal keyboard
 | OpenRGB for lighting; input-remapper for G-key macros

Logitech G502 LIGHTSPEED mouse on POWERPLAY
 | As a normal mouse
 | Piper (libratbag) for DPI and buttons; Solaar for battery and receiver pairing

Logitech PRO X 2 LIGHTSPEED headset
 | As a USB audio device
 | EQ, sidetone and battery readout are G HUB-only; try HeadsetControl

LG monitor
 | Yes
 | ddcutil for brightness and input switching; LG's Windows utility has no Linux version

Blackmagic DaVinci Resolve control panels
 | Unverified
 | Check Blackmagic's Linux panel support before relying on them

Canon TS6400 (inkjet, scanner) and LBP6230 (laser)
 | Yes, with different effort
 | TS6400 over the network via driverless IPP and SANE; LBP6230 needs the CAPT driver from the AUR

ASUS board lighting (AURA)
 | Yes
 | OpenRGB; fan control via CoolerControl

Realtek Bluetooth adapter
 | Yes
 | KDE's Bluetooth settings (BlueZ)

The printer query timed out during the inventory, so the printer names above come from the installed Canon software, not from Windows' printer list.
Data and settings to back up before wiping
About 57 GB of personal data sits in the user profile, and 48 GB of that is OneDrive, which is already in the cloud. If you take the dual-boot route none of this is at risk, but copy these before any destructive step.
Item
 | Where
 | Size
 | Note

OneDrive files
 | C:\Users\bboul\OneDrive
 | 47.9 GB, 13,993 files
 | Already synced; confirm no "online only" gaps

Google Drive
 | D: (My Drive)
 | Not measured
 | Streamed drive letter, stored in Google's cloud

Downloads
 | C:\Users\bboul\Downloads
 | 8.1 GB, 3,118 files
 | Contains a repo copy with no remote (RedClicker)

F: drive folders
 | 3D Printing, Backup, MediaSorter Removed
 | Not measured
 | Contents were not inspected

Mod Organizer data
 | H:\ModOrganizer
 | Not measured
 | Needs a recovery key to read from Linux

Project Zomboid saves
 | C:\Users\bboul\Zomboid
 | 0.42 GB, 46,985 files
 | Same folder name is used on Linux

Android and ADB data
 | .android
 | 0.5 GB
 | Contains your adb keys and any emulators

SSH keys
 | .ssh
 | 2 files
 | Copy privately; never to cloud storage unencrypted

DaVinci Resolve projects
 | AppData\Roaming\Blackmagic Design
 | 51 MB
 | Projects live in Resolve's database; export each as a .drp file from Resolve before moving

Bambu Studio and slicer profiles
 | AppData\Roaming\BambuStudio
 | 2.3 GB
 | Export presets from the app

Logitech G HUB profiles
 | AppData\Roaming\G HUB
 | 53 MB
 | Does not carry to Linux; note your DPI and lighting settings by hand

Browser profiles
 | Chrome and Edge, Default profile
 | n/a
 | Sign in to Chrome sync so bookmarks and passwords follow you

Steam Cloud covers most Steam saves automatically. Check whether your Battle.net, Riot and Gaijin games store progress on their servers; I did not verify that.
Gaps in this inventory and next steps
This inventory is complete for hardware, installed software, games and repos. It has four gaps.
File-type census was skipped (the run used -Quick), so the photo, video and 3D-model volume on your drives is unknown.

Printer list timed out, and no VPN, VS Code extension or Docker data was found (those tools appear not to be installed).

Folder contents on F:, G:\XboxGames and H:\ModOrganizer were listed by name only.

Game-by-game Linux status is verified for four titles; the rest are marked unverified.

Next steps, in order:
Save all five BitLocker recovery keys off this PC.

Commit and push project-codex, and decide what to do with the RedClicker copy in Downloads.

Export your DaVinci Resolve projects as .drp files.

Boot a CachyOS live USB (balenaEtcher is already installed) and check graphics, audio, Bluetooth, Ethernet and your Logitech devices before installing.

Install to the empty E: drive so Windows stays intact, then move your Steam library to a Linux filesystem.

Tell me to run the full census and I will add the Resolve, SSH and launcher checks to the inventory script.
Sources
Dawn of War IV on Linux, early report (GamingOnLinux)

WARDOGS developers on Linux support (GamingOnLinux)

WARDOGS anti-cheat status (bo3.gg)

Icarus on ProtonDB

DaVinci Resolve on Linux (NixOS wiki)

Resolve Studio AAC on Linux (Blackmagic forum)

Riot on Vanguard and Linux (GamingOnLinux)

Battle.net on Linux (GamingOnLinux)

","complete":true},"frame":{"slug":"f0473d6b-bfc0-4bff-a458-e809eef03935","url":"https://claude.ai/artifact/WftrUNuANjf9cS1Kw2ZGpc","artifactUrl":"https://claude.ai/artifact/WftrUNuANjf9cS1Kw2ZGpc"}}

This doc takes suggestions. Rewording what is already here ("tighten", "improve", "review", "clean up", "this is clunky") â lay the changes in the doc as suggestions: guide( items = ["topic.index", "topic.suggestions"] ) first. Small fixes met on the way (a typo) go in as suggestions with them. The same when asked to suggest, propose or mark up, when the person wants to look before it goes in, and for a question that invites changes ("Any suggestions?", "What would you change?"): suggestions in the doc on this reply, not a list in chat and not comments. An ask for only an exact fix (a typo, a stated fact), new content, a delete or a move â save the edit as usual; the same in a doc you made in this chat, for a rewrite of the whole doc, when told to edit directly, and on an unattended run. While the person is in Suggesting mode, lay it as a suggestion. The person tells you in chat to go ahead with suggestions you laid on an earlier reply ("go ahead", "do the second one") â accept the ones they mean (topic.suggestions), rather than write the change again. Any other question about the doc â answer in chat.
