# Common problems

| Symptom                                        | Likely cause and what to do                                                                              |
| ---------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| "The SIP engine did not start"                 | Port or audio device unavailable. The reason appears in the alert and in Logs                            |
| Account "Failed" with 401 or 403               | User, auth ID or password. Edit the account and type the password again                                  |
| Account "Failed" with 408 or no code           | The server did not respond. Use Test on the account and Tools → DNS                                      |
| OPTIONS answers 401, account does not register | The server is alive and asks for authentication: the problem is the credential                           |
| "Account unavailable" when calling             | The account is still opening, or it is off                                                               |
| "the destination needs a host"                 | No account chosen; type `user@host`                                                                      |
| Call connects, no audio                        | NAT. Try STUN in Settings › Network and NAT; check the RTP Report                                        |
| Audio one way only                             | Private address in the SDP. Tools → SDP points it out; set the public address                            |
| Password disappears on reopen                  | There is no system keyring: the password stayed only in memory                                           |
| TLS does not appear in the transports          | The simple-phone build has no TLS: see Tools › Engine                                                    |
| TLS account fails with 503                     | See Logs: "certificate verification error" means the server's certificate is not trusted by the system   |
| Changed network and the accounts dropped       | Settings › Network and NAT → "The network changed"                                                       |
| Windows says the app is unsafe                 | The installer is not code-signed. Choose "More info", then "Run anyway"                                  |
| Second window does not open                    | On purpose: one per user. Delete the `instance` file in the data folder if it is left over from a freeze |

To report a defect: reproduce it and attach the copied logs and the call report (History → "…"). Both
leave out credentials, but they contain numbers and addresses.
