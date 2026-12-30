# Optional daily runs and self-delivery

[中文操作](#中文操作) · [Data boundaries](privacy.md)

## Pick one operation

| Command after `python3 paperpulse.py` | Effect |
| --- | --- |
| `run` | Preview only. Fetches public papers and uses the selected reviewer. |
| `daily` | Generate locally once per slot. Record processed candidates, even if none are picked. |
| `mail` | Ask for one Gmail address and save it only in the private profile. |
| `daily --send` | Generate and submit the same message to the authenticated mailbox only. |
| `schedule --at 14:00` | Write an inactive macOS job for local generation. Add `--send` to request self-delivery when installed. |

Use `run` for testing. A completed `daily`, with or without mail, consumes the slot. Each profile has one lock and one history. A second trigger cannot run concurrently.

## Optional Gmail

The public edition uses Gmail SMTP over TLS on port 465. It neither uses a desktop connector nor requests inbox access. It has no command to send to someone else. Do not enter your primary account password.

1. Run `python3 paperpulse.py mail`. Enter your own Gmail address.
2. If your account supports [Google app passwords](https://support.google.com/accounts/answer/185833), create a dedicated password yourself. This option requires two-step verification and can be unavailable. A credential grants access beyond the self-delivery restriction in this program. Keep it private and revoke it when no longer used. Prefer local output if unavailable.
3. For unattended runs on macOS, add a password item in Keychain Access. Use the exact item name `PaperPulse SMTP` and your Gmail address as the account. Put only the app password in the password field. For a one-off manual session the program also accepts `PAPERPULSE_SMTP_SECRET` from the environment. Supply it via a secret manager. Never put it in a command argument, profile, plist or source file.
4. Check a `run` preview first. Only when ready to **send real mail** run `python3 paperpulse.py daily --send` in the foreground. Verify Keychain access and delivery yourself. An app password or CLI sign-in is never embedded in a schedule.

## macOS schedule

Use an enduring source path outside synchronized folders and protected system locations. Set up the profile, CLI sign-in and optional Keychain access before scheduling. Use the same interpreter and environment for setup and export. To generate an inactive configuration for local-only runs at 14:00, run the following.

```sh
python3 paperpulse.py schedule --at 14:00
```

For mail use `python3 paperpulse.py schedule --at 14:00 --send` instead. The generated file contains private absolute paths. Verify its contents locally. Only run the following commands if you intend to install a user LaunchAgent. Loading may run the job immediately. The example assumes the default profile and one job per macOS account. Stop if a file with this name already exists.

```sh
job=org.paperpulse.local.daily.plist
dest="$HOME/Library/LaunchAgents/$job"
mkdir -p "$HOME/Library/LaunchAgents"
test ! -e "$dest" && test ! -L "$dest" && install -m 600 "$HOME/.paperpulse/$job" "$dest" && launchctl bootstrap "gui/$(id -u)" "$dest"
```

The job checks the most recent due local slot at login, at the selected time, and every 30 minutes. The first eligible day is the export date. A login before today's scheduled time can catch up yesterday's missed slot. After a longer outage only the newest due slot runs. The feed uses the current UTC date. No job runs while the machine is off or the user is logged out. Review and sending also require their respective services. Inspect `daily.log` and `error.log` in the profile. With a custom Node installation ensure the CLI and its runtime are on the job's PATH.

To deactivate only this job and retain the file as a disabled backup, run these commands after checking the label. Wait for any active delivery to finish first. Re-export after moving the source, changing interpreters or changing schedule options.

```sh
job=org.paperpulse.local.daily.plist
dest="$HOME/Library/LaunchAgents/$job"
launchctl bootout "gui/$(id -u)/org.paperpulse.local.daily" && mv -n "$dest" "$dest.disabled.$(date +%s)"
```

## Recovery

A failure before model review permits at most two scheduled attempts per slot. Once a model review starts the automatic attempt budget for the slot is exhausted, even on invalid JSON or timeout. Manual runs can spend additional quota. A crash after SMTP submission starts can leave `pending.json`. This blocks other daily deliveries across days. Inspect your Sent folder yourself. If you can verify submission, use `python3 paperpulse.py resolve sent`. Only if you can verify non-delivery use `python3 paperpulse.py resolve unsent`. Both commands are local and never send. If uncertain, leave the block in place. SMTP acceptance does not guarantee inbox placement.

## 中文操作

先用 `run` 预览。`daily` 会记录本期，完成后当日再加发信参数也不会重发。需要投递时先运行 `python3 paperpulse.py mail` 保存本人的 Gmail 地址。按上方说明在本机钥匙串添加名为 `PaperPulse SMTP` 的密码项，账户填同一邮箱，密码填专用的应用密码。不要填写 Google 主密码。没有应用密码时可保留本地预览。此版本使用 SMTP，不复用桌面版 Gmail 插件。

确认要真实发送时才执行 `python3 paperpulse.py daily --send`。`schedule --at 14:00 --send` 仅生成配置。上面的安装命令会启用定时任务，可能立即补跑。仅需本地生成时省略 `--send`。开机登录后补最近一期，停机期间无法准点投递。模型超时后本期不会自动重复调用。投递结果不明时先查看已发送邮件，确认后按上方恢复步骤处理。
