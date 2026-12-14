[app]
title = TaskPulse B2B
package.name = taskpulseb2b
package.domain = org.taskpulse.b2b
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,html,json,db
version = 1.0.0
requirements = python3,kivy,urllib3
orientation = portrait
fullscreen = 0
android.permissions = INTERNET,ACCESS_NETWORK_STATE
android.api = 33
android.minapi = 21
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
android.build_tools_version = 33.0.2
