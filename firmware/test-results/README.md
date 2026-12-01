# Firmware test results

Output of successful test runs, stored in the repository so that they do not expire with the GitLab job artifacts.

| Folder | What | How it was run |
|--------|------|----------------|
| [`2026-12-01-ci-pico-board/`](2026-12-01-ci-pico-board/) | on-target tests `Led`, `Sensor`, `DNS`, `Mqtt`, `Sht31` on the Pico W, 12 Unity tests including the negative tests `TestDnsResolver_EmptyNameFails` (FFF) and `TestMqtt_PayloadBufferTooSmall`, 0 failures, no retries: `ctest-target-summary.log` | GitLab job `test-on-target` (job 1063164, pipeline 304858, MR !56), self-hosted runner `pico-board` with the kit, J-Link + J-Run V9.80; full log and JUnit report are job artifacts (6 months) |
| [`2026-11-26-ci-pico-board/`](2026-11-26-ci-pico-board/) | on-target tests `Led`, `Sensor`, `DNS` on the Pico W: `ctest-target.log`, `junit-target.xml` | GitLab job `test-on-target` (job 1048536, pipeline 302396, commit 37bfaa91), self-hosted runner `pico-board` with the kit, J-Link + J-Run |
| [`2026-11-30-docker/`](2026-11-30-docker/) | on-target tests `Led`, `Sensor`, `DNS`, `Mqtt`, `Sht31` on the Pico W (10 Unity tests, 0 failures): `ctest-target.log`, `junit-target.xml` | `run-target-tests-docker.ps1 -SeggerIp host.docker.internal -CtestArgs '--repeat until-pass:3'`, devcontainer image (J-Run V9.52), J-Link Remote Server V9.80 on the host. Three groups needed a second attempt because J-Run could not reconnect to the Remote Server right after the previous group (`Can not connect to J-Link via TCP/IP`); every Unity result on the board passed. J-Link serial number masked. |
| [`2026-11-26-ci-host/`](2026-11-26-ci-host/) | host tests (SHT3x conversion, CRC, MQTT payload): `ctest-host.log`, `junit-host.xml` | GitLab job `firmware-host-test` (job 1048537, same pipeline), Docker image `ubuntu:24.04` |

New runs of the on-target tests in the Docker image (`../scripts/run-target-tests-docker.sh` or `.ps1`) write their output to a new folder `<date>-docker/` here; commit it with `Refs #48`.

The `.log` files of the CI runs are extracts of the job logs: only the CTest part, without the build output and the runner lines. The `-docker` logs are the full output of the script (CMake configure, build and CTest).
