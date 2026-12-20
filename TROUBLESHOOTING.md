# Windows Troubleshooting

## Microphone unavailable

JARVIS opens the microphone only after you press **Start listening** or explicitly enable listen-on-launch. While armed, it briefly opens the device for capture windows; the status says **Listening** only while a capture stream is open. In Windows, allow desktop applications under **Settings > Privacy & security > Microphone**, then check the selected input device and its level. JARVIS does not change Windows privacy permissions for you.

## Wake phrase not recognized

The bundled local English model recognizes **Hey JARVIS**. The first phrase and command can be spoken together; otherwise wait for the voice acknowledgement and continue. Background noise, microphone placement, and regional accents can affect recognition. The small model is optimized for low-resource PCs, not maximum accuracy.

## Commands not recognized

The default Vosk speech-to-text is offline and English-only. It cannot transcribe Bengali. Choose Google recognition and Auto/Bengali on the Voice page only if you accept that command audio is sent to Google's service after wake activation. Mixed Bengali-English recognition is best-effort. The configured local/cloud AI provider affects answers, not wake detection.

PC actions require **Allow PC control** in Settings. JARVIS asks for a separate confirmation before screenshots, typing, file changes, closing apps, or system actions. The PC-control switch does not enable microphone capture.

## Tray and background operation

Tray background-on-close is off by default. Enable it under Voice to keep the assistant running after closing the window. Use the tray menu to show the window, start/pause/resume listening, or exit completely. Emergency stop pauses listening and stops speech playback where supported. Windows startup is a separate option; startup by itself does not activate the microphone.

## No speech output

Check that **Speak responses aloud** is enabled for chat. English offline speech uses Windows SAPI voices (the male/female choices depend on installed Windows voices). Bengali output needs an installed Bengali SAPI voice or the **Allow online Edge TTS** option; enabling it sends response text to Microsoft's online voice service. Check the Windows output device and JARVIS status for a reported voice error.

## Follow-up conversation

After the wake phrase, follow-up commands do not need another wake phrase. The conversation returns to wake-word mode after the configured idle timeout (3–60 seconds). Say “goodbye” or “end conversation” to close the current conversation sooner.

## Uninstall and saved data

Uninstall JARVIS through **Settings > Apps > Installed apps** or the Start Menu uninstall shortcut. `%APPDATA%\JARVIS` is retained so configuration, learned facts, memory, notes, and tasks are not silently deleted. Remove that folder yourself only if you intend to delete that data.

## Installer says JARVIS is using a file

Save your work and allow the installer to close JARVIS when prompted. Newer JARVIS versions shut down listening, speech, the system tray icon, and the voice worker before setup replaces files. If setup says the running copy is an older version, exit it using the JARVIS tray menu and retry. Do not delete the executable or skip locked files; setup aborts without replacing files if the app cannot be closed.
