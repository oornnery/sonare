# Roadmap

The order follows the specification. The state of each item is in the
[feature matrix](feature-matrix.md).

| Phase           | State in 0.0.12                                                                      |
| --------------- | ------------------------------------------------------------------------------------ |
| 0 Discovery     | Done                                                                                 |
| 1 Foundation    | Done                                                                                 |
| 2 Telephony     | Done; real audio and registration on a real server not checked                       |
| 3 Productivity  | Done                                                                                 |
| 4 Engineering   | Done, except PCAP                                                                    |
| 5 Automation    | Engine, card flow editor, templates, triggers and summary; no dragging in the flow   |
| 6 Optional AI   | Not started                                                                          |
| 7 Distribution  | Wheel, sdist and the Windows installer workflow (not yet run)                        |

## Next

1. Test with a real PBX and with real audio, on Linux, Windows and macOS.
2. Test TLS with SRTP in a full call against a PBX.
3. Run the `publish` workflow and install the `.msi` on Windows; then AppImage and AUR.
4. Optional AI, always local or with explicit consent.
