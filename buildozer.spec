[app]
title = Terra Divina
package.name = terradivina
package.domain = io.github.leteint
source.dir = .
source.include_exts = py,ttf,txt
source.exclude_dirs = .venv,dist,docs,captures,bin,.buildozer,android
version = 4.0
requirements = python3==3.11.13,hostpython3==3.11.13,pygame,pyjnius
orientation = landscape
fullscreen = 1
icon.filename = %(source.dir)s/android/icone.png
presplash.filename = %(source.dir)s/android/presplash.png
android.presplash_color = #0b1838
android.permissions = INTERNET,ACCESS_NETWORK_STATE,ACCESS_WIFI_STATE,CHANGE_WIFI_MULTICAST_STATE,WAKE_LOCK
android.api = 36
android.minapi = 24
android.archs = arm64-v8a
android.release_artifact = aab
android.accept_sdk_license = True
android.build_tools_version = 36.0.0
p4a.bootstrap = sdl2
p4a.local_recipes = %(source.dir)s/android/recettes

[buildozer]
log_level = 2
warn_on_root = 0
