fn main() {
    // tauri-build embeds the window/tray/EXE icon at compile time. Cargo
    // only tracks tauri.conf.json by default, so an icon-only change
    // (e.g. regenerating icons/ with `tauri icon`) would keep the old
    // icon baked into the binary. Watch the icon files explicitly.
    println!("cargo:rerun-if-changed=icons");
    println!("cargo:rerun-if-changed=icons/icon.ico");
    println!("cargo:rerun-if-changed=icons/icon.png");
    println!("cargo:rerun-if-changed=icons/32x32.png");
    println!("cargo:rerun-if-changed=icons/64x64.png");
    println!("cargo:rerun-if-changed=icons/128x128.png");
    println!("cargo:rerun-if-changed=icons/128x128@2x.png");
    tauri_build::build()
}
