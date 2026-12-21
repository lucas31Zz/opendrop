(function () {
    var TOKEN_KEY = "opendrop_token";
    var DEVICE_KEY = "opendrop_device";
    var DID_KEY = "opendrop_did";

    // --- Internationalization ---------------------------------------
    // English is the default (static HTML); French is applied at startup
    // when the server reports "language": "fr" in /api/info.
    var LANG = "en";

    var T = {
        en: {
            "tab.send": "Send",
            "tab.receive": "Download",
            "drop.hint": "or drop it here",
            "transfer.cancel": "Cancel",
            "success.title": "Transfer complete",
            "success.new": "Send another file",
            "error.title": "Error",
            "error.retry": "Try again",
            "files.loading": "Loading...",
            "files.empty": "No files available.",
            "files.emptyHint": "Put files in the Share folder on the PC.",
            "files.refresh": "Refresh",
            "files.download": "Download",
            "files.rateLimited": "Too many requests. Wait.",
            "files.serverError": "Server error. Try again.",
            "files.loadError": "Load failed.",
            "session.locked": "Session locked",
            "session.scanHint": "Scan the QR code shown on the PC, or enter the session code.",
            "session.codeAria": "Session code",
            "session.unlock": "Unlock",
            "session.scan": "\ud83d\udcf7 Scan QR code",
            "session.closeScanner": "Close scanner",
            "session.retry": "Try again",
            "session.expired": "Session expired or invalid. Rescan the QR code.",
            "unlock.6chars": "The code has 6 characters.",
            "unlock.tooMany": "Too many attempts. Wait a minute.",
            "unlock.invalid": "Invalid code.",
            "unlock.offline": "Server unreachable.",
            "device.paste": "Pair",
            "device.pastePlaceholder": "Paste the device token",
            "device.invalid": "Invalid device token.",
            "device.token": "Device token",
            "device.myIp": "My IP",
            "device.copy": "Copy",
            "device.copied": "Copied!",
            "device.copyFailed": "Copy failed.",
            "device.showInfo": "Share this device's info with the PC",
            "device.dissociate": "Dissociate",
            "device.needPair": "This device is not paired yet. Paste the device token below.",
            "settings.open": "Settings",
            "settings.title": "Settings",
            "settings.close": "Close",
            "settings.device": "Device",
            "settings.appearance": "Appearance",
            "settings.language": "Language",
            "settings.security": "Security",
            "settings.forbidden": "Not allowed for this session. Pair this device first.",
            "pair.title": "Pair this device",
            "pair.hint": "Your PC just opened a pairing window. Paste the device token it displays to register this device (valid for one minute).",
            "pair.submit": "Pair",
            "pair.banner": "Pairing available \u2014 tap to pair",
            "pair.showInfo": "Share this device's info with the PC",
            "appearance.light": "Light",
            "appearance.dark": "Dark",
            "lang.fr": "Fran\u00e7ais",
            "lang.en": "English",
            "trust.hint": "Install the local certificate once to remove the browser warning on this device.",
            "trust.download": "Download the certificate",
            "trust.steps": "How to install it (once per device)",
            "trust.windows": "Windows: open the downloaded file, then Install > Local Machine > Trusted Root Certification Authorities > Yes.",
            "trust.ios": "iPhone / iPad: install the profile in Settings, then Settings > General > About > Certificate Trust Settings and enable full trust for the OpenDrop Local CA.",
            "trust.android": "Android: open the downloaded file, then Install a certificate > CA certificate (a screen lock is required).",
            "trust.macos": "macOS: open the downloaded file, add it to the keychain, then in Keychain Access set Trust > Always Trust for the OpenDrop Local CA.",
            "trust.linux": "Linux: move the file to /usr/local/share/ca-certificates/opendrop-ca.crt, then run sudo update-ca-certificates.",
            "trust.guide.intro": "Your iPhone asks for Face ID or your passcode in steps 2 and 3: that is Apple's own confirmation, nothing more is needed.",
            "trust.guide.step1": "Download the profile: Safari stores the local CA and Settings offers to install it.",
            "trust.guide.step2": "Settings > General > VPN & Device Management > \"OpenDrop Local CA\" > Install (Face ID / passcode).",
            "trust.guide.step3": "Settings > General > About > Certificate Trust Settings > enable \"OpenDrop Local CA\" (Face ID / passcode).",
            "trust.guide.step4": "Close this site's tabs, then reopen this address:",
            "trust.guide.done": "Done",
            "trust.guide.progress": "Step {0} of {1}",
            "trust.guide.androidIntro": "Android installs the certificate in one go: a screen lock (pattern, PIN or fingerprint) is required - that is Google's own confirmation, nothing more is needed.",
            "trust.guide.androidStep1": "Download the certificate: your browser saves the local CA to the device (open it from Downloads).",
            "trust.guide.androidStep2": "Settings > Security > Encryption & credentials > Install a certificate > CA certificate, then pick the downloaded file (screen lock required).",
            "trust.guide.androidSamsung": "Samsung: Settings > Biometrics and security > Other security settings > Install from device storage > CA certificate.",
            "trust.guide.finished": "No more warning on this address - the padlock is green for good.",
            "trust.guide.banner": "Certificate warning? A guide to the green padlock.",
            "qr.notOpendrop": "Unrecognized QR code: not an OpenDrop link.",
            "camera.blocked": "Camera unavailable: this browser blocks access (insecure " +
                "context). Open the phone's camera app and scan the QR code: the " +
                "link opens by itself.",
            "camera.unsupported": "QR reading is not supported by this browser. Open the " +
                "phone's camera app and scan the QR code: the link opens by itself.",
            "camera.denied": "Camera access denied. Open the camera app and scan the QR " +
                "code directly.",
            "quota.unlimited": "{0} received (unlimited)",
            "quota.offline": "Server unreachable.",
            "theme.toggle": "Switch theme",
            "upload.serverError": "Server error ({0})",
            "upload.unreachable": "Could not reach the server.",
            "upload.finalizing": "Finalizing…",
            "drop.chooseFiles": "Choose files",
            "drop.folderHint": "folders arrive zipped",
            "send.preparing": "Preparing...",
            "send.preparingError": "Could not read the folder.",
            "send.optionsTitle": "Before sending",
            "send.zipPassword": "Protect the zips with a password",
            "send.zipPasswordPlaceholder": "Password",
            "send.compression": "Compression",
            "send.modeStandard": "Standard",
            "send.modeFast": "Fast",
            "send.start": "Start",
            "send.zipping": "Compressing\u2026 {0} ({1} / {2})",
            "send.tooBig": "Too big for the space left: {0} to send, {1} available ({2} over).",
            "send.zipFailed": "Could not compress the folder.",
            "success.multiple": "{0} files sent",
            "files.search": "Search files...",
            "files.newFolder": "New folder",
            "files.folderDefault": "Folder",
            "files.rename": "Rename",
            "files.root": "Home",
            "files.moveTo": "Move to...",
            "files.selectAll": "Select all",
            "files.noMatch": "No matching files.",
            "files.emptyFolder": "This folder is empty.",
            "files.deleteFolder": "Delete folder",
            "files.downloadError": "Download failed.",
            "view.aria1": "One per row",
            "view.aria2": "Two per row",
            "view.aria4": "Four per row",
            "settings.tab.general": "General",
            "nav.aria": "Navigation",
            "nav.home": "Home",
            "nav.remote": "Remote",
            "remote.pageHint": "Control this PC from your phone: live screen, screenshots and file sends.",
            "remote.title": "Remote access",
            "remote.lockHint": "Enter the code shown on the PC Remote page.",
            "remote.codeAria": "Remote access code",
            "remote.codePlaceholder": "ABCD-EFGH",
            "remote.unlock": "Unlock",
            "remote.live": "Live",
            "remote.host": "PC",
            "remote.os": "System",
            "remote.version": "Version",
            "remote.uptime": "Running for",
            "remote.address": "Address",
            "remote.monitors": "Screens",
            "remote.capture": "Screenshot {0}",
            "remote.primary": "Main",
            "remote.capturing": "Capturing screen {0}\u2026",
            "remote.screenError": "Could not capture the screen.",
            "remote.saveShot": "Save image",
            "remote.shotAlt": "Screen {0}",
            "remote.uploadTitle": "Send a file",
            "remote.destinations": "Destination folders",
            "remote.maxDest": "At most 10 folders per send.",
            "remote.chooseFiles": "Choose file(s)",
            "remote.noFile": "No file selected.",
            "remote.filesSelected": "{0} file(s) selected",
            "remote.upload": "Send",
            "remote.sending": "Sending {0} ({1}%)",
            "remote.sent": "Sent: {0} copy(ies)",
            "remote.uploadError": "Send failed.",
            "remote.disconnect": "Disconnect",
            "remote.needCode": "Enter the 8-character code.",
            "remote.invalid": "Invalid code.",
            "remote.tooMany": "Too many attempts. Wait a minute.",
            "remote.expired": "Remote session expired.",
            "remote.offline": "Server unreachable.",
            "remote.chooseOne": "Select at least one folder.",
            "remote.chooseFile": "Choose a file first.",
            "remote.maxSelected": "At most 10 folders per send.",
            "remote.folderUnavailable": "Unavailable",
            "remote.monitorsHint": "Tap a screen for a screenshot, or Live to watch it in real time.",
            "remote.watchLive": "Live",
            "remote.watchLiveAria": "Watch screen {0} live",
            "remote.liveTitle": "Live screen",
            "remote.streamAlt": "Live screen view",
            "remote.showControls": "Show controls",
            "remote.hideControls": "Hide controls",
            "remote.screenshot": "Screenshot",
            "remote.record": "Record",
            "remote.stopRecord": "Stop recording",
            "remote.recordingUnsupported": "Recording is not supported by this browser.",
            "remote.recordStarting": "Preparing recording\u2026",
            "remote.recordFailed": "Recording failed.",
            "remote.streamError": "Could not start the live screen.",
            "remote.shotReviewTitle": "Screenshot ready",
            "remote.recReviewTitle": "Recording ready",
            "remote.reviewShotAlt": "Captured screen",
            "remote.sendCapture": "Send",
            "remote.resumeStream": "Resume live",
            "remote.retry": "Retry",
            "remote.stopStream": "Stop live",
            "remote.closeStream": "Close"
        },
        fr: {
            "tab.send": "Envoyer",
            "tab.receive": "T\u00e9l\u00e9charger",
            "drop.hint": "ou d\u00e9posez ici",
            "transfer.cancel": "Annuler",
            "success.title": "Transfert termin\u00e9",
            "success.new": "Envoyer un autre fichier",
            "error.title": "Erreur",
            "error.retry": "R\u00e9essayer",
            "files.loading": "Chargement...",
            "files.empty": "Aucun fichier disponible.",
            "files.emptyHint": "Mets des fichiers dans le dossier Partage sur le PC.",
            "files.refresh": "Rafra\u00eechir",
            "files.download": "T\u00e9l\u00e9charger",
            "files.rateLimited": "Trop de requ\u00eates. Attendez.",
            "files.serverError": "Erreur serveur. R\u00e9essayez.",
            "files.loadError": "\u00c9chec du chargement.",
            "session.locked": "Session verrouill\u00e9e",
            "session.scanHint": "Scannez le QR code affich\u00e9 sur le PC, ou saisissez le code de session.",
            "session.codeAria": "Code de session",
            "session.unlock": "D\u00e9verrouiller",
            "session.scan": "\ud83d\udcf7 Scanner le QR code",
            "session.closeScanner": "Fermer le scanner",
            "session.retry": "R\u00e9essayer",
            "session.expired": "Session expir\u00e9e ou invalide. Rescannez le QR code.",
            "unlock.6chars": "Le code comporte 6 caract\u00e8res.",
            "unlock.tooMany": "Trop de tentatives. Attendez une minute.",
            "unlock.invalid": "Code invalide.",
            "unlock.offline": "Serveur injoignable.",
            "device.paste": "Associer",
            "device.pastePlaceholder": "Collez le jeton d'appareil",
            "device.invalid": "Jeton d'appareil invalide.",
            "device.token": "Jeton d'appareil",
            "device.myIp": "Mon IP",
            "device.copy": "Copier",
            "device.copied": "Copi\u00e9 !",
            "device.copyFailed": "La copie a \u00e9chou\u00e9.",
            "device.showInfo": "Partager les informations de cet appareil avec le PC",
            "device.dissociate": "Dissocier",
            "device.needPair": "Cet appareil n'est pas encore associ\u00e9. Collez le jeton d'appareil ci-dessous.",
            "settings.open": "Param\u00e8tres",
            "settings.title": "Param\u00e8tres",
            "settings.close": "Fermer",
            "settings.device": "Appareil",
            "settings.appearance": "Apparence",
            "settings.language": "Langue",
            "settings.security": "S\u00e9curit\u00e9",
            "settings.forbidden": "Refus\u00e9 pour cette session. Associez d'abord cet appareil.",
            "pair.title": "Associer cet appareil",
            "pair.hint": "Votre PC vient d'ouvrir une fen\u00eatre d'association. Collez le jeton d'appareil qu'il affiche pour enregistrer cet appareil (valable une minute).",
            "pair.submit": "Associer",
            "pair.banner": "Association disponible \u2014 appuyez pour associer",
            "pair.showInfo": "Partager les informations de cet appareil avec le PC",
            "appearance.light": "Clair",
            "appearance.dark": "Sombre",
            "lang.fr": "Fran\u00e7ais",
            "lang.en": "English",
            "trust.hint": "Installez le certificat local une fois pour supprimer l'avertissement du navigateur sur cet appareil.",
            "trust.download": "T\u00e9l\u00e9charger le certificat",
            "trust.steps": "Comment l'installer (une fois par appareil)",
            "trust.windows": "Windows : ouvrez le fichier t\u00e9l\u00e9charg\u00e9, puis Installer > Ordinateur local > Autorit\u00e9s de certification racines de confiance > Oui.",
            "trust.ios": "iPhone / iPad : installez le profil dans R\u00e9glages, puis R\u00e9glages > G\u00e9n\u00e9ral > \u00c0 propos > R\u00e9glages des certificats de confiance et activez la confiance totale pour l'autorit\u00e9 de certification OpenDrop Local CA.",
            "trust.android": "Android : ouvrez le fichier t\u00e9l\u00e9charg\u00e9, puis Installer un certificat > Certificat d'autorit\u00e9 de certification (un verrou d'\u00e9cran est requis).",
            "trust.macos": "macOS : ouvrez le fichier t\u00e9l\u00e9charg\u00e9, ajoutez-le au trousseau, puis dans Acc\u00e8s aux trousseaux r\u00e9glez Confiance > Faire toujours confiance pour l'autorit\u00e9 OpenDrop Local CA.",
            "trust.linux": "Linux : d\u00e9placez le fichier vers /usr/local/share/ca-certificates/opendrop-ca.crt, puis lancez sudo update-ca-certificates.",
            "trust.guide.intro": "Votre iPhone demande Face ID ou votre code aux \u00e9tapes 2 et 3 : c'est la confirmation d'Apple elle-m\u00eame, rien d'autre n'est n\u00e9cessaire.",
            "trust.guide.step1": "T\u00e9l\u00e9chargez le profil : Safari enregistre la CA locale et R\u00e9glages propose de l'installer.",
            "trust.guide.step2": "R\u00e9glages > G\u00e9n\u00e9ral > VPN et gestion des appareils > \u00ab OpenDrop Local CA \u00bb > Installer (Face ID / code).",
            "trust.guide.step3": "R\u00e9glages > G\u00e9n\u00e9ral > \u00c0 propos > Validation des certificats > activer \u00ab OpenDrop Local CA \u00bb (Face ID / code).",
            "trust.guide.step4": "Fermez les onglets de ce site, puis rouvrez cette adresse :",
            "trust.guide.done": "Fait",
            "trust.guide.progress": "\u00c9tape {0} sur {1}",
            "trust.guide.androidIntro": "Android installe le certificat en une fois : un verrou d'\u00e9cran (sch\u00e9ma, code ou empreinte) est demand\u00e9 - c'est la confirmation de Google, rien d'autre n'est n\u00e9cessaire.",
            "trust.guide.androidStep1": "T\u00e9l\u00e9chargez le certificat : votre navigateur enregistre la CA locale sur l'appareil (ouvrez-la depuis T\u00e9l\u00e9chargements).",
            "trust.guide.androidStep2": "R\u00e9glages > S\u00e9curit\u00e9 > Chiffrement et identifiants > Installer un certificat > Certificat d'autorit\u00e9, puis choisissez le fichier t\u00e9l\u00e9charg\u00e9 (verrou d'\u00e9cran requis).",
            "trust.guide.androidSamsung": "Samsung : R\u00e9glages > Biophysique et s\u00e9curit\u00e9 > Autres param\u00e8tres de s\u00e9curit\u00e9 > Installer depuis le stockage de l'appareil > CA.",
            "trust.guide.finished": "Plus d'avertissement sur cette adresse : le cadenas est vert pour de bon.",
            "trust.guide.banner": "Avertissement de certificat ? Un guide pour le cadenas vert.",
            "qr.notOpendrop": "QR code non reconnu : ce n'est pas un lien OpenDrop.",
            "camera.blocked": "Cam\u00e9ra indisponible : ce navigateur bloque l'acc\u00e8s (contexte " +
                "non s\u00e9curis\u00e9). Ouvrez l'appareil photo du t\u00e9l\u00e9phone et scannez " +
                "le QR : le lien s'ouvre tout seul.",
            "camera.unsupported": "Lecture de QR non prise en charge par ce navigateur. Ouvrez " +
                "l'appareil photo du t\u00e9l\u00e9phone et scannez le QR : le lien " +
                "s'ouvre tout seul.",
            "camera.denied": "Acc\u00e8s cam\u00e9ra refus\u00e9. Ouvrez l'appareil photo et scannez le QR directement.",
            "quota.unlimited": "{0} re\u00e7us (illimit\u00e9)",
            "quota.offline": "Serveur injoignable.",
            "theme.toggle": "Changer de th\u00e8me",
            "upload.serverError": "Erreur serveur ({0})",
            "upload.unreachable": "Impossible de contacter le serveur.",
            "upload.finalizing": "Finalisation\u2026",
            "drop.chooseFiles": "Choisir des fichiers",
            "drop.folderHint": "les dossiers arrivent compress\u00e9s en zip",
            "send.preparing": "Pr\u00e9paration...",
            "send.preparingError": "Impossible de lire le dossier.",
            "send.optionsTitle": "Avant d'envoyer",
            "send.zipPassword": "Prot\u00e9ger les zip par un mot de passe",
            "send.zipPasswordPlaceholder": "Mot de passe",
            "send.compression": "Compression",
            "send.modeStandard": "Standard",
            "send.modeFast": "Rapide",
            "send.start": "Commencer",
            "send.zipping": "Compression\u2026 {0} ({1} / {2})",
            "send.tooBig": "Trop grand pour l'espace restant : {0} \u00e0 envoyer, {1} disponible(s) ({2} de trop).",
            "send.zipFailed": "Impossible de compresser le dossier.",
            "success.multiple": "{0} fichiers envoy\u00e9s",
            "files.search": "Rechercher des fichiers...",
            "files.newFolder": "Nouveau dossier",
            "files.folderDefault": "Dossier",
            "files.rename": "Renommer",
            "files.root": "Accueil",
            "files.moveTo": "D\u00e9placer vers...",
            "files.selectAll": "Tout cocher",
            "files.noMatch": "Aucun fichier correspondant.",
            "files.emptyFolder": "Ce dossier est vide.",
            "files.deleteFolder": "Supprimer le dossier",
            "files.downloadError": "\u00c9chec du t\u00e9l\u00e9chargement.",
            "view.aria1": "Un par ligne",
            "view.aria2": "Deux par ligne",
            "view.aria4": "Quatre par ligne",
            "settings.tab.general": "G\u00e9n\u00e9ral",
            "nav.aria": "Navigation",
            "nav.home": "Accueil",
            "nav.remote": "Distant",
            "remote.pageHint": "Pilotez ce PC depuis votre t\u00e9l\u00e9phone : \u00e9cran en direct, captures et envoi de fichiers.",
            "remote.title": "Acc\u00e8s distant",
            "remote.lockHint": "Saisissez le code affich\u00e9 dans la page Distant du PC.",
            "remote.codeAria": "Code d'acc\u00e8s distant",
            "remote.codePlaceholder": "ABCD-EFGH",
            "remote.unlock": "D\u00e9verrouiller",
            "remote.live": "En direct",
            "remote.host": "PC",
            "remote.os": "Syst\u00e8me",
            "remote.version": "Version",
            "remote.uptime": "Actif depuis",
            "remote.address": "Adresse",
            "remote.monitors": "\u00c9crans",
            "remote.capture": "Capture {0}",
            "remote.primary": "Principal",
            "remote.capturing": "Capture de l'\u00e9cran {0}\u2026",
            "remote.screenError": "Impossible de capturer l'\u00e9cran.",
            "remote.saveShot": "Enregistrer l'image",
            "remote.shotAlt": "\u00c9cran {0}",
            "remote.uploadTitle": "Envoyer un fichier",
            "remote.destinations": "Dossiers de destination",
            "remote.maxDest": "Au plus 10 dossiers par envoi.",
            "remote.chooseFiles": "Choisir un ou plusieurs fichiers",
            "remote.noFile": "Aucun fichier s\u00e9lectionn\u00e9.",
            "remote.filesSelected": "{0} fichier(s) s\u00e9lectionn\u00e9(s)",
            "remote.upload": "Envoyer",
            "remote.sending": "Envoi de {0} ({1}%)",
            "remote.sent": "Envoy\u00e9 : {0} copie(s)",
            "remote.uploadError": "\u00c9chec de l'envoi.",
            "remote.disconnect": "D\u00e9connecter",
            "remote.needCode": "Saisissez le code \u00e0 8 caract\u00e8res.",
            "remote.invalid": "Code invalide.",
            "remote.tooMany": "Trop de tentatives. Patientez une minute.",
            "remote.expired": "Session distante expir\u00e9e.",
            "remote.offline": "Serveur injoignable.",
            "remote.chooseOne": "S\u00e9lectionnez au moins un dossier.",
            "remote.chooseFile": "Choisissez d'abord un fichier.",
            "remote.maxSelected": "Au plus 10 dossiers par envoi.",
            "remote.folderUnavailable": "Indisponible",
            "remote.monitorsHint": "Touchez un \u00e9cran pour une capture, ou Direct pour le voir en temps r\u00e9el.",
            "remote.watchLive": "Direct",
            "remote.watchLiveAria": "Voir l'\u00e9cran {0} en direct",
            "remote.liveTitle": "\u00c9cran en direct",
            "remote.streamAlt": "Vue en direct de l'\u00e9cran",
            "remote.showControls": "Afficher les contr\u00f4les",
            "remote.hideControls": "Masquer les contr\u00f4les",
            "remote.screenshot": "Capture d'\u00e9cran",
            "remote.record": "Enregistrer",
            "remote.stopRecord": "Arr\u00eater l'enregistrement",
            "remote.recordingUnsupported": "L'enregistrement n'est pas pris en charge par ce navigateur.",
            "remote.recordStarting": "Pr\u00e9paration de l'enregistrement\u2026",
            "remote.recordFailed": "L'enregistrement a \u00e9chou\u00e9.",
            "remote.streamError": "Impossible de d\u00e9marrer l'\u00e9cran en direct.",
            "remote.shotReviewTitle": "Capture pr\u00eate",
            "remote.recReviewTitle": "Enregistrement pr\u00eat",
            "remote.reviewShotAlt": "\u00c9cran captur\u00e9",
            "remote.sendCapture": "Envoyer",
            "remote.resumeStream": "Reprendre le direct",
            "remote.retry": "R\u00e9essayer",
            "remote.stopStream": "Quitter le direct",
            "remote.closeStream": "Fermer"
        }
    };

    // Variadic: t("key", a, b, ...) replaces {0}, {1}, ... in order.
    function t(key) {
        var dict = T[LANG] || T.en;
        var text = dict[key];
        if (text === undefined) text = T.en[key];
        if (text === undefined) text = key;
        for (var i = 1; i < arguments.length; i++) {
            text = text.replace("{" + (i - 1) + "}", arguments[i]);
        }
        return text;
    }

    // --- Transfer guard: beforeunload + tab title --------------------
    // While a zip or a send is really in flight the tab title carries
    // the percentage - "<pct>% · OpenDrop", a language-neutral format
    // on purpose - and beforeunload asks for confirmation instead of
    // dropping the transfer. The title is restored to BASE_TITLE on
    // EVERY exit path (success, cancel, zip cancel, errors), so a
    // finished transfer never leaves a "leave site?" prompt behind.
    // No Notification API: the permission prompt is not worth the UI.
    var BASE_TITLE = document.title;
    var transferActive = false;

    // on = a real transfer starts/ends; pct (optional) is the
    // percentage displayed next to the base title while it runs.
    function setTransferActive(on, pct) {
        transferActive = !!on;
        document.title = transferActive
            ? (typeof pct === "number" ? pct : 0) + "% \u00b7 OpenDrop"
            : BASE_TITLE;
    }

    // ONE listener, registered once at module level: it only checks
    // the flag, so nothing but a real transfer arms the prompt.
    window.addEventListener("beforeunload", function (e) {
        if (!transferActive) return;
        e.preventDefault();
        e.returnValue = "Transfer in progress";
        return e.returnValue;
    });

    // --- Service worker -----------------------------------------------
    // Registers only in a secure context (https or localhost): the API
    // simply does not exist elsewhere, so the feature check comes
    // first. Registration failures are silent BY DESIGN - an old
    // browser, a disabled worker or a refused registration must never
    // disturb the app; it just runs without the offline shell.
    if ("serviceWorker" in navigator) {
        navigator.serviceWorker.register("/sw.js").catch(function () {});
    }

    // --- theme -------------------------------------------------------
    // The desktop app publishes its light/dark choice on /api/info. This
    // page follows it by default; the button overrides it for this device
    // only, and the override is dropped as soon as the PC theme changes
    // (so following the PC again is never a manual chore).
    var THEME_KEY = "opendrop_theme";
    var THEME_BASE_KEY = "opendrop_theme_base";
    // Theme ids the server can publish: the same list as
    // src/opendrop/themes.py. Anything else falls back to "dark".
    var VALID_THEMES = ["light", "dark"];
    var serverTheme = "dark";
    var theme = "dark";

    function storeRead(key) {
        try { return localStorage.getItem(key); } catch (e) { return null; }
    }

    function storeWrite(key, value) {
        try { localStorage.setItem(key, value); } catch (e) { /* private mode */ }
    }

    function storeForget(key) {
        try { localStorage.removeItem(key); } catch (e) { /* private mode */ }
    }

    function isValidTheme(value) {
        return VALID_THEMES.indexOf(value) >= 0;
    }

    function normalizeTheme(value) {
        return isValidTheme(value) ? value : "dark";
    }

    function resolveTheme() {
        var base = normalizeTheme(serverTheme);
        var override = storeRead(THEME_KEY);
        if (isValidTheme(override)) {
            if (storeRead(THEME_BASE_KEY) === base) return override;
            storeForget(THEME_KEY);
            storeForget(THEME_BASE_KEY);
        }
        return base;
    }

    function applyTheme() {
        theme = resolveTheme();
        document.documentElement.setAttribute("data-theme", theme);
        var button = document.getElementById("theme-toggle");
        if (button) {
            // The icon shows the theme a tap switches to.
            button.textContent = theme === "dark" ? "\u2600" : "\u263e";
            var label = t("theme.toggle");
            button.title = label;
            button.setAttribute("aria-label", label);
        }
        var meta = document.querySelector('meta[name="theme-color"]');
        // Matches the --bg token of the active theme, so the browser
        // chrome blends into the page instead of stopping at a flat colour.
        if (meta) meta.setAttribute("content", theme === "dark" ? "#161513" : "#f5f2eb");
    }

    function toggleTheme() {
        storeWrite(THEME_KEY, theme === "dark" ? "light" : "dark");
        storeWrite(THEME_BASE_KEY, normalizeTheme(serverTheme));
        applyTheme();
    }

    var themeButton = document.getElementById("theme-toggle");
    if (themeButton) themeButton.addEventListener("click", toggleTheme);
    applyTheme();

    function applyLang() {
        document.documentElement.lang = LANG;
        var nodes = document.querySelectorAll("[data-i18n]");
        for (var i = 0; i < nodes.length; i++) {
            nodes[i].textContent = t(nodes[i].getAttribute("data-i18n"));
        }
        var attrs = document.querySelectorAll("[data-i18n-attr]");
        for (var j = 0; j < attrs.length; j++) {
            // Comma-separated pairs: "aria-label:key.one,title:key.two".
            // A single pair (the original form) still works.
            var pairs = attrs[j].getAttribute("data-i18n-attr").split(",");
            for (var k = 0; k < pairs.length; k++) {
                var spec = pairs[k].split(":");
                if (spec.length === 2) attrs[j].setAttribute(spec[0], t(spec[1]));
            }
        }
        applyTheme();
    }

    // Every request carries a deadline. A server that accepts the TCP
    // connection but never answers (frozen handler, Wi-Fi gone, phone
    // locked mid-handshake) must surface as an error the user can act on
    // instead of leaving the page stuck on a silent, near-black screen.
    function fetchWithTimeout(url, options, ms) {
        var opts = options || {};
        if (typeof AbortController === "undefined") return fetch(url, opts);
        var ctrl = new AbortController();
        var timer = setTimeout(function () { ctrl.abort(); }, ms);
        opts.signal = ctrl.signal;
        return fetch(url, opts).finally(function () { clearTimeout(timer); });
    }

    // Ask the server which language and theme it was configured with.
    fetchWithTimeout("/api/info", null, 10000)
        .then(function (r) { return r.json(); })
        .then(function (info) {
            if (info && info.lang === "fr" && LANG !== "fr") {
                LANG = "fr";
                applyLang();
            }
            if (info && normalizeTheme(info.theme) !== serverTheme) {
                serverTheme = normalizeTheme(info.theme);
                applyTheme();
            }
            // Settings overlay (defined below, hoisted): refresh the
            // active light/dark + lang buttons if it is already open.
            syncSettingsChoices();
            // The iOS guide's progress line is language-dependent and
            // applyLang only rewrites [data-i18n] nodes, so repaint it.
            renderTrustGuide();
        })
        .catch(function () { /* server unreachable: keep the defaults */ });

    function storeToken(value) {
        try {
            localStorage.setItem(TOKEN_KEY, value);
        } catch (e) {
            // storage unavailable (private mode): nothing we can do
        }
    }

    function clearToken() {
        try {
            localStorage.removeItem(TOKEN_KEY);
        } catch (e) {
            // storage unavailable
        }
    }

    function getToken() {
        var fromUrl = new URLSearchParams(window.location.search).get("token");
        if (fromUrl) {
            storeToken(fromUrl);
            // Remove the secret from the address bar: it must not stay in
            // the history, screenshots or Referer headers.
            try {
                history.replaceState(null, "", location.pathname);
            } catch (e) {
                // ignore
            }
            return fromUrl;
        }
        try {
            return localStorage.getItem(TOKEN_KEY) || "";
        } catch (e) {
            return "";
        }
    }

    // --- Device plumbing ---------------------------------------------
    // A paired phone keeps the long-lived device token in localStorage
    // and sends it (plus a stable per-browser id) on every request: the
    // server trusts a registered IP outright and re-registers a healed
    // one, which is how pairing survives restarts and token rotations.

    // One 32-char alnum id per browser, generated once and persisted.
    function getDid() {
        var did = storeRead(DID_KEY);
        if (did) return did;
        var alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
        var out = "";
        var rnd = new Uint8Array(1);
        while (out.length < 32) {
            if (window.crypto && window.crypto.getRandomValues) {
                window.crypto.getRandomValues(rnd);
            } else {
                // Old-browser fallback: not a secret, only an identifier.
                rnd[0] = Math.floor(Math.random() * 256);
            }
            // 62 does not divide 256: drop the tail so every character
            // of the alphabet stays equally likely.
            if (rnd[0] >= 248) continue;
            out += alphabet.charAt(rnd[0] % 62);
        }
        storeWrite(DID_KEY, out);
        return out;
    }

    // Query string for every authenticated request: the session token,
    // the device token when this browser has one (heals/registers the
    // caller's IP), and the stable per-browser id the server stores on
    // the record. `extra` must bring its own leading "&" when present.
    function authQuery(extra) {
        var dev = storeRead(DEVICE_KEY) || "";
        return "token=" + encodeURIComponent(token) +
            (dev ? "&device=" + encodeURIComponent(dev) : "") +
            "&did=" + encodeURIComponent(getDid()) +
            (extra || "");
    }

    const token = getToken();

    var appEl = document.getElementById("app");
    var sessionScreen = document.getElementById("session-screen");
    var sessionDetail = document.getElementById("session-detail");

    function showSessionScreen(detail) {
        appEl.style.display = "none";
        sessionDetail.textContent = detail || "";
        sessionDetail.style.display = detail ? "" : "none";
        sessionScreen.style.display = "";
    }

    function endSession(detail) {
        // Only clear the stored token if it is the same as this page's:
        // a QR rescanned in another tab may have replaced it.
        var stored = "";
        try {
            stored = localStorage.getItem(TOKEN_KEY) || "";
        } catch (e) {
            // storage unavailable
        }
        if (!stored || stored === token) {
            clearToken();
        }
        showSessionScreen(detail);
    }

    var btnSessionRetry = document.getElementById("btn-session-retry");
    if (btnSessionRetry) {
        btnSessionRetry.addEventListener("click", function () {
            location.reload();
        });
    }

    // --- Unlock by code ---
    var codeInput = document.getElementById("code-input");
    var btnUnlock = document.getElementById("btn-unlock");
    var unlockError = document.getElementById("unlock-error");

    function showUnlockError(message) {
        unlockError.textContent = message;
        unlockError.style.display = message ? "" : "none";
    }

    function normalizeCode(value) {
        return (value || "").toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 6);
    }

    function unlockWithCode() {
        var code = normalizeCode(codeInput.value);
        if (code.length !== 6) {
            showUnlockError(t("unlock.6chars"));
            return;
        }
        showUnlockError("");
        btnUnlock.disabled = true;
        fetchWithTimeout("/api/session/unlock?code=" + encodeURIComponent(code),
            { method: "POST" }, 10000)
            .then(function (r) {
                return r.json().then(function (data) { return { status: r.status, data: data }; });
            })
            .then(function (res) {
                btnUnlock.disabled = false;
                if (res.status === 200 && res.data.token) {
                    storeToken(res.data.token);
                    location.reload();
                    return;
                }
                if (res.status === 429) {
                    showUnlockError(t("unlock.tooMany"));
                    return;
                }
                showUnlockError(res.data.error || t("unlock.invalid"));
            })
            .catch(function () {
                btnUnlock.disabled = false;
                showUnlockError(t("unlock.offline"));
            });
    }

    codeInput.addEventListener("input", function () {
        codeInput.value = normalizeCode(codeInput.value);
    });
    codeInput.addEventListener("keydown", function (e) {
        if (e.key === "Enter") unlockWithCode();
    });
    btnUnlock.addEventListener("click", unlockWithCode);

    // --- Pairing by pasting the device token --------------------------
    // The desktop shows its device token (Settings > Devices). Pasting
    // it here registers this IP with the server and hands back a fresh
    // session token, so the page reloads straight into the app - no
    // code, no QR, from then on this IP opens unlocked.
    var pasteInput = document.getElementById("paste-input");
    var btnPaste = document.getElementById("btn-paste");
    var pasteError = document.getElementById("paste-error");

    function showPasteError(message) {
        pasteError.textContent = message;
        pasteError.style.display = message ? "" : "none";
    }

    // `ctx` routes the in-flight button and the error line: the settings
    // overlay passes its own pair (`btn-settings-paste` /
    // `#settings-paste-error`); without it the lock-screen field is used.
    function pairWithToken(value, shareInfo, ctx) {
        var btn = (ctx && ctx.btn) || btnPaste;
        var report = (ctx && ctx.report) || showPasteError;
        var device = (value || "").trim();
        // Obvious garbage never reaches the server: the pair endpoint is
        // rate-limited to 5/min per IP.
        if (!/^[A-Za-z0-9]{32}$/.test(device)) {
            report(t("device.invalid"));
            return;
        }
        report("");
        btn.disabled = true;
        fetchWithTimeout("/api/device/pair?device=" + encodeURIComponent(device) +
            "&did=" + encodeURIComponent(getDid()) +
            "&share_info=" + (shareInfo ? "1" : "0"),
            { method: "POST" }, 10000)
            .then(function (r) {
                return r.json().then(function (data) { return { status: r.status, data: data }; });
            })
            .then(function (res) {
                if (res.status === 200 && res.data.token) {
                    storeToken(res.data.token);
                    if (res.data.device) storeWrite(DEVICE_KEY, res.data.device);
                    location.reload();
                    return;
                }
                btn.disabled = false;
                if (res.status === 429) {
                    report(t("unlock.tooMany"));
                } else {
                    report(t("device.invalid"));
                }
            })
            .catch(function () {
                btn.disabled = false;
                report(t("unlock.offline"));
            });
    }

    btnPaste.addEventListener("click", function () {
        pairWithToken(pasteInput.value, false);
    });
    pasteInput.addEventListener("keydown", function (e) {
        if (e.key === "Enter") pairWithToken(pasteInput.value, false);
    });

    // --- Settings overlay (the gear) ----------------------------------
    // The gear lives inside #app, so the lock/unlock display toggle
    // hides it with the rest of the app. The overlay sits at body level:
    // a self-dissociate leaves it open over the lock screen, where its
    // paste field is how this device pairs again.
    // Opening fires ONE GET /api/device/status - a single render
    // request, never a poll.
    var settingsScreen = document.getElementById("settings-screen");
    var settingsBtn = document.getElementById("settings-btn");
    var settingsError = document.getElementById("settings-error");
    var settingsAssociated = document.getElementById("settings-associated");
    var settingsUnpaired = document.getElementById("settings-unpaired");
    var deviceTokenEl = document.getElementById("device-token");
    var settingsMyIp = document.getElementById("settings-my-ip");
    var btnCopyToken = document.getElementById("btn-copy-token");
    var chkShareInfo = document.getElementById("chk-share-info");
    var btnDissociate = document.getElementById("btn-dissociate");
    var settingsPaste = document.getElementById("settings-paste");
    var btnSettingsPaste = document.getElementById("btn-settings-paste");
    var settingsPasteError = document.getElementById("settings-paste-error");
    var settingsClose = document.getElementById("settings-close");
    var copyTimer = 0;
    var statusEpoch = 0;       // a re-open ignores the previous answer
    var armedDissociate = 0;   // timer id: first tap arms, second acts

    function showSettingsError(message) {
        settingsError.textContent = message;
        settingsError.style.display = message ? "" : "none";
    }

    function showSettingsPasteError(message) {
        settingsPasteError.textContent = message;
        settingsPasteError.style.display = message ? "" : "none";
    }

    // Active state on the theme/language choices. Called on open and
    // from the /api/info handler (hoisted), so a late answer cannot
    // leave stale buttons highlighted behind the overlay.
    function syncSettingsChoices() {
        var light = document.getElementById("set-theme-light");
        var dark = document.getElementById("set-theme-dark");
        if (light) light.classList.toggle("active", serverTheme === "light");
        if (dark) dark.classList.toggle("active", serverTheme === "dark");
        var fr = document.getElementById("set-lang-fr");
        var en = document.getElementById("set-lang-en");
        if (fr) fr.classList.toggle("active", LANG === "fr");
        if (en) en.classList.toggle("active", LANG === "en");
    }

    function disarmDissociate() {
        if (!armedDissociate) return;
        window.clearTimeout(armedDissociate);
        armedDissociate = 0;
        btnDissociate.classList.remove("armed");
        btnDissociate.textContent = t("device.dissociate");
    }

    function renderDeviceStatus(data) {
        var associated = !!(data && data.associated);
        disarmDissociate();
        settingsAssociated.style.display = associated ? "" : "none";
        settingsUnpaired.style.display = associated ? "none" : "";
        if (!associated) return;
        deviceTokenEl.textContent = data.device_token || "";
        settingsMyIp.textContent = data.my_ip || "";
        chkShareInfo.checked = !!data.share_info;
    }

    function openSettings() {
        showSettingsError("");
        showSettingsPasteError("");
        settingsScreen.style.display = "flex";
        syncSettingsChoices();
        var epoch = ++statusEpoch;
        fetchWithTimeout("/api/device/status?" + authQuery(), null, 10000)
            .then(function (r) {
                if (r.status === 401 || r.status === 403) return { forbidden: true };
                if (!r.ok) throw new Error("http " + r.status);
                return r.json();
            })
            .then(function (data) {
                if (epoch !== statusEpoch) return;      // reopened meanwhile
                if (data && data.forbidden) {
                    // Stale session: pasting the device token re-pairs.
                    renderDeviceStatus(null);
                    showSettingsError(t("settings.forbidden"));
                    return;
                }
                renderDeviceStatus(data);
            })
            .catch(function () {
                if (epoch !== statusEpoch) return;
                showSettingsError(t("quota.offline"));
            });
    }

    function closeSettings() {
        statusEpoch++;      // an in-flight answer must not repaint us
        settingsScreen.style.display = "none";
        disarmDissociate();
        showSettingsError("");
    }

    // Every settings POST carries BOTH keys: the server normalizes a
    // missing one to its default, so sending only what changed would
    // silently reset the sibling setting (lang -> en, theme -> dark).
    function postSettings(query, onOk) {
        showSettingsError("");
        fetchWithTimeout("/api/settings?" + query + "&" + authQuery(),
            { method: "POST" }, 10000)
            .then(function (r) {
                return r.json().then(function (data) { return { status: r.status, data: data }; });
            })
            .then(function (res) {
                if (res.status === 200) { onOk(res.data); return; }
                if (res.status === 401 || res.status === 403) {
                    showSettingsError(t("settings.forbidden"));
                } else if (res.status === 429) {
                    showSettingsError(t("unlock.tooMany"));
                } else {
                    showSettingsError(t("files.serverError"));
                }
            })
            .catch(function () {
                showSettingsError(t("quota.offline"));
            });
    }

    // Apparence: live apply - no reload (the local override keys are
    // dropped so the server's new choice is what the page resolves).
    document.getElementById("set-theme-light").addEventListener("click", function () {
        postSettings("lang=" + encodeURIComponent(LANG) + "&theme=light",
            function (data) {
                storeForget(THEME_KEY);
                storeForget(THEME_BASE_KEY);
                serverTheme = (data && data.theme) || "light";
                applyTheme();
                syncSettingsChoices();
            });
    });
    document.getElementById("set-theme-dark").addEventListener("click", function () {
        postSettings("lang=" + encodeURIComponent(LANG) + "&theme=dark",
            function (data) {
                storeForget(THEME_KEY);
                storeForget(THEME_BASE_KEY);
                serverTheme = (data && data.theme) || "dark";
                applyTheme();
                syncSettingsChoices();
            });
    });

    // Langue: the server-side change only shows after a reload, so the
    // page reloads right away and re-reads /api/info.
    document.getElementById("set-lang-fr").addEventListener("click", function () {
        postSettings("lang=fr&theme=" + encodeURIComponent(serverTheme),
            function () { location.reload(); });
    });
    document.getElementById("set-lang-en").addEventListener("click", function () {
        postSettings("lang=en&theme=" + encodeURIComponent(serverTheme),
            function () { location.reload(); });
    });

    // Trust: download the local CA anchor (served as an attachment by
    // /ca.crt) - the OS certificate installer takes over from there.
    document.getElementById("trust-download").addEventListener("click", function () {
        location.href = "/ca.crt";
    });

    // --- Platform trust guide -----------------------------------------
    // iOS and Android both offer NO API that would let a page (or an
    // app) install a certificate or flip the trust settings - only MDM
    // on a supervised device can do that silently. The confirmation
    // (Face ID / passcode on iOS, screen lock on Android) is the OS's
    // own gate, so the most an app can automate is the GUIDANCE: the
    // device is detected from the user agent and the matching checklist
    // unfolds - iOS walks the two Settings taps, Android the one
    // certificate install - carrying this origin verbatim (the last
    // step is the only one to repeat after an IP change), remembering
    // its progress per device, with a body-level banner opening it from
    // the very first visit - the exact moment the red certificate
    // interstitial sends the visitor back to us. Detection may be
    // wrong: the full per-OS list stays below, only reordered to lead
    // with the detected system.
    var TRUST_KEY = "opendrop_trust_steps";
    var TRUST_BANNER_KEY = "opendrop_trust_banner";

    // ios | android | windows | macos | linux | null. Mobile first
    // (their tell-tales are unambiguous); iPadOS 13+ is checked before
    // macos because it hides behind a Macintosh user agent.
    function guidePlatform() {
        var ua = navigator.userAgent || "";
        if (/iPad|iPhone|iPod/.test(ua)) return "ios";
        if (/Macintosh/.test(ua) && (navigator.maxTouchPoints || 0) > 1) return "ios";
        if (/Android/.test(ua)) return "android";
        if (/Windows/.test(ua)) return "windows";
        if (/Macintosh|Mac OS X/.test(ua)) return "macos";
        if (/Linux/.test(ua)) return "linux";
        return null;
    }

    // What a mobile platform unfolds: its body and its step ids in
    // order. A device runs ONE of them - the other body is never shown
    // (and, being display:none, never clickable).
    var GUIDE_SPECS = {
        ios: {
            body: "trust-guide-ios",
            steps: ["trust-step-1", "trust-step-2", "trust-step-3", "trust-step-4"]
        },
        android: {
            body: "trust-guide-android",
            steps: ["trust-step-a1", "trust-step-a2", "trust-step-a3"]
        }
    };

    function trustStepsRead() {
        return (storeRead(TRUST_KEY) || "").split(",")
            .map(function (p) { return p === "1"; });
    }

    function trustStepsWrite(steps) {
        storeWrite(TRUST_KEY, steps.map(function (s) {
            return s ? "1" : "0";
        }).join(","));
    }

    // Ticks, progress line ("the NEXT step" while incomplete) and the
    // banner are all derived from the stored state, so a reload, a
    // language switch or an IP change never loses the thread. The
    // platform is re-read on every render: it selects WHICH checklist
    // shows and how many steps it has.
    function renderTrustGuide() {
        var platform = guidePlatform();
        var spec = GUIDE_SPECS[platform] || null;   // null on desktop
        var guide = document.getElementById("trust-guide");
        if (guide) guide.style.display = spec ? "" : "none";
        var name;
        for (name in GUIDE_SPECS) {
            var body = document.getElementById(GUIDE_SPECS[name].body);
            if (body) body.style.display = (spec && name === platform) ? "" : "none";
        }
        var steps = trustStepsRead();
        var total = spec ? spec.steps.length : 0;
        var done = 0;
        var i;
        if (spec) {
            for (i = 0; i < total; i++) {
                var step = document.getElementById(spec.steps[i]);
                if (step) step.classList.toggle("done", !!steps[i]);
                if (steps[i]) done++;
            }
        }
        var complete = !!spec && done === total;
        var progress = document.getElementById("trust-progress");
        var finish = document.getElementById("trust-finish");
        if (progress) {
            progress.textContent = complete ? "" :
                t("trust.guide.progress", String(done + 1), String(total));
        }
        if (finish) finish.style.display = complete ? "" : "none";
        var banner = document.getElementById("trust-banner");
        if (banner) {
            banner.style.display = (spec && !complete &&
                storeRead(TRUST_BANNER_KEY) !== "hidden") ? "" : "none";
        }
    }

    // The manual list below keeps EVERY system (the detection can be
    // wrong) - the detected one is only promoted to the first line.
    function promoteOsLine(platform) {
        if (!platform) return;
        var list = document.querySelector("#trust-steps .trust-list");
        if (!list) return;
        var line = list.querySelector('[data-os="' + platform + '"]');
        if (line && line !== list.firstElementChild) {
            list.insertBefore(line, list.firstElementChild);
        }
    }

    // Both checklists close with the SAME live origin ("reopen this
    // address"): filled once here, for whichever guide the device runs.
    var trustGuideEl = document.getElementById("trust-guide");
    var trustOriginIds = ["trust-origin", "trust-origin-android"];
    var oi;
    for (oi = 0; oi < trustOriginIds.length; oi++) {
        var originEl = document.getElementById(trustOriginIds[oi]);
        if (originEl) originEl.textContent = location.origin;
    }

    // Every tick button of BOTH checklists toggles the same stored
    // state: a device runs one guide, the other body can never be
    // clicked.
    Array.prototype.forEach.call(
        document.querySelectorAll("[data-trust-step]"),
        function (btn) {
            btn.addEventListener("click", function () {
                var steps = trustStepsRead();
                var index = parseInt(btn.getAttribute("data-trust-step"), 10) - 1;
                steps[index] = !steps[index];
                trustStepsWrite(steps);
                renderTrustGuide();
            });
        }
    );

    function goCa() { location.href = "/ca.crt"; }
    document.getElementById("trust-guide-download")
        .addEventListener("click", goCa);
    document.getElementById("trust-guide-download-android")
        .addEventListener("click", goCa);

    // The address never gets typed: the copy button feeds it straight
    // back into the address bar (one binder per checklist's button).
    function bindTrustCopy(id) {
        var btn = document.getElementById(id);
        if (!btn) return;
        btn.addEventListener("click", function () {
            function say(message) {
                btn.textContent = message;
                window.setTimeout(function () {
                    btn.textContent = t("device.copy");
                }, 1600);
            }
            function ok() { say(t("device.copied")); }
            function fail() { say(t("device.copyFailed")); }
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(location.origin).then(ok, function () {
                    if (copyTokenFallback(location.origin)) ok();
                    else fail();
                });
            } else if (copyTokenFallback(location.origin)) {
                ok();
            } else {
                fail();
            }
        });
    }
    bindTrustCopy("trust-copy");
    bindTrustCopy("trust-copy-android");

    // Detected system first, every other system one scroll lower.
    promoteOsLine(guidePlatform());
    renderTrustGuide();

    // The banner is body-level, therefore always present: tapping it
    // opens the Security section and lands on the checklist.
    var trustBanner = document.getElementById("trust-banner");
    document.getElementById("trust-banner-open").addEventListener("click", function () {
        trustBanner.style.display = "none";
        openSettings();
        renderTrustGuide();
        trustGuideEl.scrollIntoView({ behavior: "smooth", block: "center" });
    });
    document.getElementById("trust-banner-close").addEventListener("click", function () {
        storeWrite(TRUST_BANNER_KEY, "hidden");
        renderTrustGuide();
    });

    // Appareil / share_info: the checkbox posts the new preference; a
    // refused write is rolled back so the box never lies.
    chkShareInfo.addEventListener("change", function () {
        var want = chkShareInfo.checked;
        showSettingsError("");
        fetchWithTimeout("/api/device/prefs?share_info=" + (want ? "1" : "0") +
            "&" + authQuery(), { method: "POST" }, 10000)
            .then(function (r) {
                if (r.status === 200) return true;
                if (r.status === 401 || r.status === 403) {
                    showSettingsError(t("settings.forbidden"));
                } else if (r.status === 429) {
                    showSettingsError(t("unlock.tooMany"));
                } else {
                    showSettingsError(t("files.serverError"));
                }
                return false;
            })
            .then(function (ok) {
                if (!ok) chkShareInfo.checked = !want;
            })
            .catch(function () {
                chkShareInfo.checked = !want;
                showSettingsError(t("quota.offline"));
            });
    });

    // Appareil / dissociate: same two-tap arm as the folder delete -
    // the first tap turns the label into a tick, the second one (within
    // 3.5 s) posts. window.confirm() was rejected for folders and is
    // equally wrong here.
    function dissociateNow() {
        disarmDissociate();
        showSettingsError("");
        fetchWithTimeout("/api/device/dissociate?" + authQuery(),
            { method: "POST" }, 10000)
            .then(function (r) {
                if (r.status === 200) return true;
                if (r.status === 401 || r.status === 403) {
                    showSettingsError(t("settings.forbidden"));
                } else if (r.status === 429) {
                    showSettingsError(t("unlock.tooMany"));
                } else {
                    showSettingsError(t("files.serverError"));
                }
                return false;
            })
            .then(function (ok) {
                if (!ok) return;
                // The server killed this browser's credentials: drop
                // them all and land on the lock screen. The overlay
                // stays open on purpose - its paste field is the way
                // back in.
                storeForget(TOKEN_KEY);
                storeForget(DEVICE_KEY);
                storeForget(DID_KEY);
                showSessionScreen("");
                renderDeviceStatus(null);
            })
            .catch(function () {
                showSettingsError(t("quota.offline"));
            });
    }

    btnDissociate.addEventListener("click", function () {
        if (armedDissociate) { dissociateNow(); return; }
        btnDissociate.classList.add("armed");
        btnDissociate.textContent = "\u2713";     // tick: "tap again"
        armedDissociate = window.setTimeout(disarmDissociate, 3500);
    });

    // Appareil / copy: clipboard API first, execCommand fallback for
    // browsers (or contexts) where the async API refuses.
    function copyFeedback(message) {
        window.clearTimeout(copyTimer);
        btnCopyToken.textContent = message;
        copyTimer = window.setTimeout(function () {
            btnCopyToken.textContent = t("device.copy");
        }, 1600);
    }

    function copyTokenFallback(text) {
        try {
            var ta = document.createElement("textarea");
            ta.value = text;
            ta.setAttribute("readonly", "");
            ta.style.position = "fixed";
            ta.style.opacity = "0";
            document.body.appendChild(ta);
            ta.select();
            var ok = document.execCommand("copy");
            document.body.removeChild(ta);
            return ok;
        } catch (e) {
            return false;
        }
    }

    btnCopyToken.addEventListener("click", function () {
        var text = deviceTokenEl.textContent;
        if (!text) return;
        function ok() { copyFeedback(t("device.copied")); }
        function fail() { showSettingsError(t("device.copyFailed")); }
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(text).then(ok, function () {
                if (copyTokenFallback(text)) ok();
                else fail();
            });
        } else if (copyTokenFallback(text)) {
            ok();
        } else {
            fail();
        }
    });

    // Appareil / re-pair field (not-associated state).
    var settingsPairCtx = {
        btn: btnSettingsPaste,
        report: showSettingsPasteError
    };
    btnSettingsPaste.addEventListener("click", function () {
        pairWithToken(settingsPaste.value, false, settingsPairCtx);
    });
    settingsPaste.addEventListener("keydown", function (e) {
        if (e.key === "Enter") pairWithToken(settingsPaste.value, false, settingsPairCtx);
    });

    settingsBtn.addEventListener("click", openSettings);
    settingsClose.addEventListener("click", closeSettings);
    // Tap the dimmed backdrop (the overlay itself) to dismiss.
    settingsScreen.addEventListener("click", function (e) {
        if (e.target === settingsScreen) closeSettings();
    });
    document.addEventListener("keydown", function (e) {
        if (e.key !== "Escape") return;
        // The live viewer sits above the settings sheet: Escape first
        // leaves the viewer, a second Escape closes Settings.
        if (remoteStreamOpen) {
            closeRemoteStream();
            return;
        }
        if (settingsScreen.style.display !== "none") closeSettings();
    });

    // --- QR scanner (mobile only) ---
    var btnScan = document.getElementById("btn-scan");
    var scanner = document.getElementById("scanner");
    var scannerVideo = document.getElementById("scanner-video");
    var btnScanClose = document.getElementById("btn-scan-close");
    var scanStream = null;
    var scanTimer = null;

    function stopScanner() {
        if (scanTimer) {
            clearInterval(scanTimer);
            scanTimer = null;
        }
        if (scanStream) {
            scanStream.getTracks().forEach(function (track) { track.stop(); });
            scanStream = null;
        }
        scanner.style.display = "none";
    }

    function handleScanned(rawValue) {
        var match = /[?&]token=([A-Za-z0-9]+)/.exec(rawValue);
        if (!match) {
            showUnlockError(t("qr.notOpendrop"));
            return;
        }
        storeToken(match[1]);
        stopScanner();
        location.reload();
    }

    // --- Decoder choice: Chrome and Edge ship BarcodeDetector, but
    // Safari (every iPhone) and Firefox do not - there the frames are
    // decoded by the bundled jsQR, fetched on demand so browsers with
    // the native detector never download it.
    var jsqrLoading = false;
    var jsqrWaiters = [];

    function flushJsQr(ok) {
        var waiters = jsqrWaiters;
        jsqrWaiters = [];
        for (var i = 0; i < waiters.length; i++) waiters[i](ok);
    }

    function withJsQR(done) {
        if (window.jsQR) { done(true); return; }
        jsqrWaiters.push(done);
        if (jsqrLoading) return;
        jsqrLoading = true;
        var script = document.createElement("script");
        script.src = "/jsqr.min.js";
        script.onload = function () {
            jsqrLoading = false;
            flushJsQr(typeof window.jsQR === "function");
        };
        script.onerror = function () {
            jsqrLoading = false;
            flushJsQr(false);
        };
        document.head.appendChild(script);
    }

    function startNativeLoop() {
        var detector = new window.BarcodeDetector({ formats: ["qr_code"] });
        var detecting = false;
        scanTimer = setInterval(function () {
            // Never queue a second detect() while one is running: on a
            // slow phone the promises would pile up and starve the UI.
            if (detecting) return;
            // Same pause as the jsQR loop: no decoding work while the
            // tab sits in the background.
            if (document.hidden) return;
            detecting = true;
            detector.detect(scannerVideo).then(function (codes) {
                if (codes && codes.length) handleScanned(codes[0].rawValue);
            }).catch(function () { /* no QR in view */ })
              .finally(function () { detecting = false; });
        }, 400);
    }

    function startJsQrLoop() {
        // jsQR runs on the CPU: the frame is shrunk to 480px wide first,
        // which is plenty to read a code filling the phone screen.
        var canvas = document.createElement("canvas");
        var ctx = canvas.getContext("2d", { willReadFrequently: true });
        scanTimer = setInterval(function () {
            if (document.hidden || !scannerVideo.videoWidth) return;
            var w = scannerVideo.videoWidth;
            var h = scannerVideo.videoHeight;
            var target = Math.min(w, 480);
            var targetH = Math.round(h * (target / w));
            if (canvas.width !== target || canvas.height !== targetH) {
                canvas.width = target;
                canvas.height = targetH;
            }
            ctx.drawImage(scannerVideo, 0, 0, target, targetH);
            var frame = ctx.getImageData(0, 0, target, targetH);
            // The code comes from a screen: normal polarity, skip the
            // inversion passes.
            var code = window.jsQR(frame.data, frame.width, frame.height, {
                inversionAttempts: "dontInvert"
            });
            if (code && code.data) handleScanned(code.data);
        }, 400);
    }

    function openCamera(useNative) {
        // Never two streams or two loops: tapping Scan again restarts.
        stopScanner();
        navigator.mediaDevices.getUserMedia({
            video: { facingMode: { ideal: "environment" } },
            audio: false
        }).then(function (stream) {
            scanStream = stream;
            scanner.style.display = "";
            scannerVideo.srcObject = stream;
            // iOS paints the stream only once play() runs, even with
            // playsinline and muted (this call sits in the tap gesture).
            var playing = scannerVideo.play();
            if (playing && playing.catch) playing.catch(function () { /* autoplay */ });
            if (useNative) startNativeLoop();
            else startJsQrLoop();
        }).catch(function () {
            showUnlockError(t("camera.denied"));
        });
    }

    function startScanner() {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            showUnlockError(t("camera.blocked"));
            return;
        }
        if (typeof window.BarcodeDetector !== "undefined") {
            openCamera(true);
            return;
        }
        withJsQR(function (ok) {
            if (ok) openCamera(false);
            else showUnlockError(t("camera.unsupported"));
        });
    }

    btnScan.addEventListener("click", startScanner);
    btnScanClose.addEventListener("click", stopScanner);

    // Scanner button: phones and tablets only.
    if (window.matchMedia && window.matchMedia("(pointer: coarse)").matches) {
        btnScan.style.display = "";
    }

    // --- Overlay scrollbar: the native bar is hidden in style.css and a
    // pill thumb (same gradient and glow as the desktop app) rides the
    // right edge. It shows while the page moves or the pointer comes
    // near, hides again once you stop, and can be dragged. It lives
    // above the no-token guard: the session screen must scroll too.
    var scrollThumb = document.createElement("div");
    scrollThumb.className = "scroll-thumb";
    scrollThumb.setAttribute("aria-hidden", "true");
    document.body.appendChild(scrollThumb);

    var scrollHideTimer = 0;

    function scrollMetrics() {
        var root = document.documentElement;
        return {
            scrollable: Math.max(0, root.scrollHeight - window.innerHeight),
            track: window.innerHeight,
            total: root.scrollHeight
        };
    }

    // Perf (iOS): scroll and pointermove fire faster than the screen
    // refreshes, and every old call did forced-layout reads
    // (scrollHeight) followed by style writes - a read/write thrash
    // loop worth up to 60 layouts per second while scrolling. All
    // paths now coalesce into ONE paint per animation frame, and a
    // write whose value did not change is skipped (inline-style reads
    // never force layout).
    var thumbFrame = 0;
    var thumbWantShow = false;

    function paintScrollThumb() {
        var m = scrollMetrics();
        if (m.scrollable < 8) {
            // Nothing to scroll: the pill must not float around.
            scrollThumb.classList.remove("visible");
            if (scrollThumb.style.pointerEvents !== "") {
                scrollThumb.style.pointerEvents = "";
            }
            return;
        }
        // Short pages get a longer thumb, exactly like a native bar.
        var h = Math.max(34, m.track * (m.track / m.total));
        var travel = m.track - h;
        var y = travel > 0 ? (window.scrollY / m.scrollable) * travel : 0;
        var hs = h + "px";
        var ys = y.toFixed(1) + "px";
        if (scrollThumb.style.height !== hs) scrollThumb.style.height = hs;
        if (scrollThumb.style.getPropertyValue("--y") !== ys) {
            scrollThumb.style.setProperty("--y", ys);
        }
        if (scrollThumb.style.pointerEvents !== "auto") {
            scrollThumb.style.pointerEvents = "auto";
        }
    }

    // One rAF at most per frame; `show` also (re)arms the hide timer,
    // so the pill stays up while the page moves exactly like before.
    function scheduleScrollThumb(show) {
        thumbWantShow = thumbWantShow || !!show;
        if (thumbFrame) return;
        thumbFrame = window.requestAnimationFrame(function () {
            thumbFrame = 0;
            var showNow = thumbWantShow;
            thumbWantShow = false;
            paintScrollThumb();
            if (!showNow) return;
            scrollThumb.classList.add("visible");
            window.clearTimeout(scrollHideTimer);
            scrollHideTimer = window.setTimeout(function () {
                // Stays up while it is hovered or dragged.
                if (!scrollThumb.matches(":hover, :active")) {
                    scrollThumb.classList.remove("visible");
                }
            }, 900);
        });
    }

    window.addEventListener("scroll", function () {
        scheduleScrollThumb(true);
    }, { passive: true });
    window.addEventListener("resize", function () {
        scheduleScrollThumb(false);
    });
    window.addEventListener("pointermove", function (e) {
        if (e.clientX > window.innerWidth - 48) scheduleScrollThumb(true);
    }, { passive: true });

    var scrollDragging = false;
    var scrollGrab = 0;

    scrollThumb.addEventListener("pointerdown", function (e) {
        scrollDragging = true;
        scrollGrab = e.clientY - scrollThumb.getBoundingClientRect().top;
        scrollThumb.classList.add("dragging");
        scrollThumb.setPointerCapture(e.pointerId);
        e.preventDefault();
    });

    scrollThumb.addEventListener("pointermove", function (e) {
        if (!scrollDragging) return;
        var m = scrollMetrics();
        var travel = m.track - scrollThumb.offsetHeight;
        if (travel <= 0 || m.scrollable <= 0) return;
        var y = Math.min(travel, Math.max(0, e.clientY - scrollGrab));
        window.scrollTo(0, (y / travel) * m.scrollable);
    });

    ["pointerup", "pointercancel"].forEach(function (type) {
        scrollThumb.addEventListener(type, function () {
            scrollDragging = false;
            scrollThumb.classList.remove("dragging");
        });
    });

    scheduleScrollThumb(true);

    // --- Pairing push: overlay + busy banner -------------------------
    // Every quota tick reports the desktop's pairing window and whether
    // this IP is registered. An unregistered page gets the pairing
    // overlay pushed once per window - unless a transfer is running,
    // where only the banner pill shows (a tap on it opens the overlay
    // by hand: the only way in while busy). Closing the overlay by any
    // path is a "not now" for the rest of the window; the flag resets
    // when the window expires, so the NEXT window can push again.
    var pairScreen = document.getElementById("pair-screen");
    var pairBanner = document.getElementById("pair-banner");
    var pairToken = document.getElementById("pair-token");
    var btnPair = document.getElementById("btn-pair");
    var btnPairClose = document.getElementById("btn-pair-close");
    var chkPairShowInfo = document.getElementById("chk-pair-showinfo");
    var pairError = document.getElementById("pair-error");
    var PAIR_DISMISSED_KEY = "opendrop_pair_dismissed";
    var pairManuallyOpened = false;   // banner-tap open: survives busy
                                      // ticks (the only way in while busy)
    var pairFromLink = false;         // #pair= link: the overlay the
                                      // desktop's QR/link opened stays up
                                      // (quota ticks never step it down)

    // sessionStorage, not localStorage: the dismissal belongs to this
    // tab's pairing window, not to the device's whole pairing life.
    function pairDismissed() {
        try { return sessionStorage.getItem(PAIR_DISMISSED_KEY) === "1"; }
        catch (e) { return false; }
    }

    function setPairDismissed(value) {
        try {
            if (value) sessionStorage.setItem(PAIR_DISMISSED_KEY, "1");
            else sessionStorage.removeItem(PAIR_DISMISSED_KEY);
        } catch (e) { /* private mode: dismissal is per-page then */ }
    }

    function showPairError(message) {
        pairError.textContent = message;
        pairError.style.display = message ? "" : "none";
    }

    // `manual` marks a deliberate open (the banner tap): while the
    // transfer runs, quota ticks must not step THAT overlay down -
    // only an auto-pushed one yields to the busy guard.
    function openPairScreen(manual) {
        showPairError("");
        pairToken.value = "";              // never prefill a secret
        chkPairShowInfo.checked = false;   // share_info=0 unless opted in
        pairManuallyOpened = !!manual;
        pairScreen.style.display = "flex";
    }

    // Any manual close (Close pill, backdrop tap, Escape) is a "not
    // now": the quota tick must not push the overlay again this window.
    // It also releases the #pair= pin: the user saw the link's overlay
    // and turned it down.
    function closePairScreen() {
        setPairDismissed(true);
        pairManuallyOpened = false;
        pairFromLink = false;
        pairScreen.style.display = "none";
    }

    var pairPairCtx = {
        btn: btnPair,
        report: showPairError
    };
    btnPair.addEventListener("click", function () {
        // Boolean, not "1"/"0": pairWithToken does its own ternary and
        // the string "0" is truthy.
        pairWithToken(pairToken.value, chkPairShowInfo.checked, pairPairCtx);
    });
    pairToken.addEventListener("keydown", function (e) {
        if (e.key === "Enter") btnPair.click();
    });
    btnPairClose.addEventListener("click", closePairScreen);
    // The banner is the only way into the overlay while busy.
    pairBanner.addEventListener("click", function () {
        openPairScreen(true);
    });
    // Tap the dimmed backdrop (the overlay itself) to dismiss.
    pairScreen.addEventListener("click", function (e) {
        if (e.target === pairScreen) closePairScreen();
    });
    document.addEventListener("keydown", function (e) {
        if (e.key === "Escape" && pairScreen.style.display !== "none") closePairScreen();
    });

    // Reads the pairing link/QR hash (desktop "Pour parrainer" section); nothing auto-submits.
    // The link itself carries the pairing token, so it IS the desktop's
    // pairing consent: it opens the overlay pre-filled even in a browser
    // that paired before (the "Open in browser" / QR-scan report), and
    // pairFromLink pins it open - no pairing window backs it in
    // production (nothing opens /api/device/pairing), so a quota tick
    // would otherwise close it on the next 5 s beat. Only an explicit
    // close or a successful pair (page reload) releases the pin.
    (function () {
        var m = /^#pair=([A-Za-z0-9]{32})$/.exec(location.hash || "");
        if (!m) return;
        var tok = m[1];
        history.replaceState(null, "", location.pathname + location.search);
        openPairScreen(true);
        var input = document.getElementById("pair-token");
        if (input) input.value = tok; // after openPairScreen: it clears the field
        pairFromLink = true;
    })();

    // --- Remote access: PC code, live info, screenshots, uploads --------
    // A phone unlocks with the code shown in the desktop app (the
    // Remote page in its side navigation). The server hands back a
    // scoped remote token that opens
    // ONLY the /api/remote/* routes: it never unlocks Send or Download,
    // and rotating the code on the PC invalidates it.
    var RTOKEN_KEY = "opendrop_remote";
    var rtoken = storeRead(RTOKEN_KEY) || "";
    var remotePollTimer = 0;
    var remotePollBusy = false;
    var remoteInfo = null;
    var remoteMonitorsSig = "";
    var remoteDestSig = "";
    var remoteSelected = null;      // null until the first info arrives
    var remoteShotUrl = "";
    var remoteShotBusy = false;
    var remoteUploading = false;
    // Live screen viewer: one monitor mirrored as an MJPEG feed; the
    // optional recording is drawn into a canvas and captured with the
    // browser's MediaRecorder (no audio, stays on the phone).
    var remoteStreamOpen = false;
    // Bumped on every open/close so a late screenshot or upload reply
    // from a previous viewer can never touch a newly opened one.
    var remoteStreamSession = 0;
    var remoteStreamMonitor = 0;
    var remoteStreamExpectFeed = false;
    var remoteStreamReviewMode = "";    // "" | "shot" | "recording" | "error"
    var remoteStreamCapture = null;     // { blob, name, kind }
    var remoteStreamPreviewUrl = "";
    var remoteStreamSending = false;
    var remoteStreamPendingShot = false;
    var remoteStreamBarOpen = false;
    var remoteStreamBarTimer = 0;
    var remoteStreamFlashTimer = 0;
    var remoteStreamRecorder = null;
    var remoteStreamRecState = "idle";  // idle | recording | stopping
    var remoteStreamRecChunks = [];
    var remoteStreamRecMime = "";
    var remoteStreamRecStartedAt = 0;
    var remoteStreamRecTimer = 0;
    var remoteStreamRecFailed = false;
    var remoteStreamCanvas = null;
    var remoteStreamCanvasStream = null;
    var remoteStreamDrawRaf = 0;
    // Smaller slices than the desktop upload: mobile networks and the
    // server's part rate limiter prefer steady moderate chunks.
    var REMOTE_SLICE_SIZE = 4 * 1024 * 1024;

    var remLock = document.getElementById("remote-lock");
    var remPanel = document.getElementById("remote-panel");
    var remCodeInput = document.getElementById("remote-code-input");
    var btnRemoteUnlock = document.getElementById("btn-remote-unlock");
    var remError = document.getElementById("remote-error");
    var remHost = document.getElementById("remote-host");
    var remOs = document.getElementById("remote-os");
    var remVersion = document.getElementById("remote-version");
    var remUptime = document.getElementById("remote-uptime");
    var remAddress = document.getElementById("remote-address");
    var remMonitors = document.getElementById("remote-monitors");
    var remShotStatus = document.getElementById("remote-shot-status");
    var remShotWrap = document.getElementById("remote-shot-wrap");
    var remShot = document.getElementById("remote-shot");
    var remShotSave = document.getElementById("remote-shot-save");
    var remDestinations = document.getElementById("remote-destinations");
    var remFileInput = document.getElementById("remote-file-input");
    var remFileName = document.getElementById("remote-file-name");
    var btnRemoteUpload = document.getElementById("btn-remote-upload");
    var remProgress = document.getElementById("remote-progress");
    var remProgressBar = document.getElementById("remote-progress-bar");
    var remUploadStatus = document.getElementById("remote-upload-status");
    var btnRemoteDisconnect = document.getElementById("btn-remote-disconnect");
    var shellEl = document.getElementById("shell");
    var navHome = document.getElementById("nav-home");
    var navRemote = document.getElementById("nav-remote");
    var pageHome = document.getElementById("page-home");
    var pageRemote = document.getElementById("page-remote");
    var currentPage = "home";
    var remStream = document.getElementById("remote-stream");
    var remStreamImg = document.getElementById("remote-stream-img");
    var remStreamLiveText = document.getElementById("remote-stream-live-text");
    var remStreamRec = document.getElementById("remote-stream-rec");
    var remStreamRecTime = document.getElementById("remote-stream-rec-time");
    var remStreamArrow = document.getElementById("remote-stream-arrow");
    var remStreamBar = document.getElementById("remote-stream-bar");
    var btnStreamShot = document.getElementById("btn-stream-shot");
    var btnStreamRec = document.getElementById("btn-stream-rec");
    var btnStreamClose = document.getElementById("btn-stream-close");
    var remReview = document.getElementById("remote-review");
    var remReviewTitle = document.getElementById("remote-review-title");
    var remReviewStatus = document.getElementById("remote-review-status");
    var remReviewShot = document.getElementById("remote-review-shot");
    var remReviewVideo = document.getElementById("remote-review-video");
    var remReviewDests = document.getElementById("remote-review-dests");
    var remReviewProgress = document.getElementById("remote-review-progress");
    var remReviewProgressBar = document.getElementById("remote-review-progress-bar");
    var btnStreamSend = document.getElementById("btn-stream-send");
    var btnStreamResume = document.getElementById("btn-stream-resume");
    var btnStreamReviewClose = document.getElementById("btn-stream-review-close");
    var remStreamDestinations = document.getElementById("remote-stream-destinations");

    function showRemoteError(message) {
        remError.textContent = message || "";
        remError.style.display = message ? "" : "none";
    }

    function showRemoteUploadStatus(message, isError) {
        remUploadStatus.textContent = message || "";
        remUploadStatus.style.display = message ? "" : "none";
        remUploadStatus.classList.toggle("error", !!isError);
    }

    function normalizeRemoteCode(value) {
        var raw = String(value || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
        return raw.slice(0, 8);
    }

    function remoteFormatUptime(seconds) {
        var s = Math.max(0, Math.floor(Number(seconds) || 0));
        var d = Math.floor(s / 86400);
        var h = Math.floor((s % 86400) / 3600);
        var m = Math.floor((s % 3600) / 60);
        if (d > 0) return d + "d " + h + "h";
        if (h > 0) return h + "h " + (m < 10 ? "0" : "") + m + "m";
        if (m > 0) return m + "m " + (s % 60) + "s";
        return s + "s";
    }

    function stopRemotePolling() {
        if (remotePollTimer) {
            window.clearInterval(remotePollTimer);
            remotePollTimer = 0;
        }
    }

    function startRemotePolling() {
        if (remotePollTimer) return;
        refreshRemoteInfo();
        remotePollTimer = window.setInterval(function () {
            if (!document.hidden) refreshRemoteInfo();
        }, 2500);
    }

    function remoteExpired() {
        closeRemoteStream();
        rtoken = "";
        storeForget(RTOKEN_KEY);
        remoteInfo = null;
        syncRemotePage();
        showRemoteError(t("remote.expired"));
    }

    // Remote is a top-level page reached from the side navigation, not a
    // Settings tab. Polling runs only while that page is active.
    function syncRemotePage() {
        if (!remLock || !remPanel) return;
        if (rtoken) {
            remLock.style.display = "none";
            remPanel.style.display = "";
            if (currentPage === "remote") startRemotePolling();
            else stopRemotePolling();
        } else {
            remLock.style.display = "";
            remPanel.style.display = "none";
            stopRemotePolling();
        }
    }

    function switchPage(name) {
        currentPage = name === "remote" ? "remote" : "home";
        var onRemote = currentPage === "remote";
        if (shellEl) shellEl.classList.toggle("remote-active", onRemote);
        if (navHome) {
            navHome.classList.toggle("active", !onRemote);
            if (onRemote) navHome.removeAttribute("aria-current");
            else navHome.setAttribute("aria-current", "page");
        }
        if (navRemote) {
            navRemote.classList.toggle("active", onRemote);
            if (onRemote) navRemote.setAttribute("aria-current", "page");
            else navRemote.removeAttribute("aria-current");
        }
        if (pageHome) pageHome.style.display = onRemote ? "none" : "";
        if (pageRemote) pageRemote.style.display = onRemote ? "" : "none";
        if (onRemote) syncRemotePage();
        else stopRemotePolling();
    }

    function remoteDestIds() {
        var ids = [];
        if (!remoteSelected) return ids;
        for (var key in remoteSelected) {
            if (remoteSelected[key] === true) ids.push(Number(key));
        }
        return ids;
    }

    function showStreamReviewStatus(message, isError) {
        if (!remReviewStatus) return;
        remReviewStatus.textContent = message || "";
        remReviewStatus.style.display = message ? "" : "none";
        remReviewStatus.classList.toggle("error", !!isError);
    }

    function syncRemoteDestChecks() {
        var containers = [remDestinations, remStreamDestinations];
        for (var c = 0; c < containers.length; c++) {
            if (!containers[c]) continue;
            var boxes = containers[c].querySelectorAll("input[type=checkbox]");
            for (var j = 0; j < boxes.length; j++) {
                boxes[j].checked = !!(remoteSelected && remoteSelected[boxes[j].value] === true);
            }
        }
    }

    function onRemoteDestToggle(box, dest, maxDest) {
        if (!remoteSelected) remoteSelected = {};
        if (box.checked) {
            var ids = remoteDestIds();
            if (ids.length >= maxDest) {
                box.checked = false;
                showRemoteUploadStatus(t("remote.maxSelected"), true);
                showStreamReviewStatus(t("remote.maxSelected"), true);
                syncRemoteDestChecks();
                return;
            }
            remoteSelected[String(dest.id)] = true;
        } else {
            delete remoteSelected[String(dest.id)];
        }
        showRemoteUploadStatus("", false);
        showStreamReviewStatus("", false);
        syncRemoteDestChecks();
    }

    function buildRemoteDestRow(dest, maxDest) {
        var row = document.createElement("label");
        row.className = "remote-dest-row" + (dest.available ? "" : " unavailable");
        var box = document.createElement("input");
        box.type = "checkbox";
        box.value = String(dest.id);
        box.disabled = !dest.available;
        box.addEventListener("change", function () {
            onRemoteDestToggle(box, dest, maxDest);
        });
        var text = document.createElement("span");
        text.className = "remote-dest-name";
        text.textContent = dest.name;
        var sub = document.createElement("span");
        sub.className = "remote-dest-sub";
        sub.textContent = dest.available
            ? (dest.parent || "")
            : t("remote.folderUnavailable");
        row.appendChild(box);
        row.appendChild(text);
        row.appendChild(sub);
        return row;
    }

    function renderRemoteDestinations(destinations, maxDest) {
        var sig = JSON.stringify([destinations, maxDest]);
        if (sig !== remoteDestSig) {
            remoteDestSig = sig;
            if (remDestinations) remDestinations.innerHTML = "";
            if (remStreamDestinations) remStreamDestinations.innerHTML = "";
            for (var i = 0; i < destinations.length; i++) {
                if (remDestinations) {
                    remDestinations.appendChild(buildRemoteDestRow(destinations[i], maxDest));
                }
                if (remStreamDestinations) {
                    remStreamDestinations.appendChild(buildRemoteDestRow(destinations[i], maxDest));
                }
            }
        }
        syncRemoteDestChecks();
    }

    function renderRemoteInfo(info) {
        remoteInfo = info;
        remHost.textContent = info.hostname || "";
        remOs.textContent = info.platform || "";
        remVersion.textContent = info.version || "";
        remUptime.textContent = remoteFormatUptime(info.uptime_seconds);
        remAddress.textContent = (info.ip || "") + ":" + (info.port || "");

        var monitors = info.monitors || [];
        var sig = JSON.stringify(monitors);
        if (sig !== remoteMonitorsSig) {
            remoteMonitorsSig = sig;
            remMonitors.innerHTML = "";
            for (var i = 0; i < monitors.length; i++) {
                (function (mon) {
                    var row = document.createElement("div");
                    row.className = "remote-monitor-row";
                    var btn = document.createElement("button");
                    btn.type = "button";
                    btn.className = "remote-monitor-btn";
                    btn.setAttribute("aria-label", t("remote.capture", String(mon.id)));
                    var num = document.createElement("span");
                    num.className = "remote-monitor-num";
                    num.textContent = String(mon.id);
                    var body = document.createElement("span");
                    body.className = "remote-monitor-body";
                    var title = document.createElement("span");
                    title.className = "remote-monitor-title";
                    title.textContent = t("remote.capture", String(mon.id));
                    var meta = document.createElement("span");
                    meta.className = "remote-monitor-meta";
                    var bits = [];
                    if (mon.width && mon.height) bits.push(mon.width + " \u00d7 " + mon.height);
                    if (mon.primary) bits.push(t("remote.primary"));
                    meta.textContent = bits.join(" \u00b7 ");
                    body.appendChild(title);
                    if (meta.textContent) body.appendChild(meta);
                    btn.appendChild(num);
                    btn.appendChild(body);
                    btn.addEventListener("click", function () { captureRemoteScreen(mon.id); });
                    var live = document.createElement("button");
                    live.type = "button";
                    live.className = "remote-monitor-live";
                    live.textContent = t("remote.watchLive");
                    live.setAttribute("aria-label", t("remote.watchLiveAria", String(mon.id)));
                    live.title = t("remote.watchLiveAria", String(mon.id));
                    live.addEventListener("click", function () { openRemoteStream(mon.id); });
                    row.appendChild(btn);
                    row.appendChild(live);
                    remMonitors.appendChild(row);
                })(monitors[i]);
            }
        }

        var dests = info.destinations || [];
        var maxDest = Number(info.max_destinations) || 10;
        if (remoteSelected === null) {
            remoteSelected = {};
            for (var d = 0; d < dests.length; d++) {
                if (dests[d].available) {
                    remoteSelected[String(dests[d].id)] = true;
                    break;
                }
            }
        } else {
            // Drop selections whose folder disappeared or became unavailable.
            var known = {};
            for (var k = 0; k < dests.length; k++) {
                if (dests[k].available) known[String(dests[k].id)] = true;
            }
            for (var key in remoteSelected) {
                if (!known[key]) delete remoteSelected[key];
            }
        }
        renderRemoteDestinations(dests, maxDest);
    }

    function refreshRemoteInfo() {
        if (!rtoken || remotePollBusy) return;
        remotePollBusy = true;
        var asked = rtoken;
        fetchWithTimeout("/api/remote/info?rtoken=" + encodeURIComponent(asked), null, 8000)
            .then(function (r) {
                if (r.status === 401 || r.status === 403) return { expired: true };
                if (!r.ok) throw new Error("http " + r.status);
                return r.json();
            })
            .then(function (data) {
                remotePollBusy = false;
                if (asked !== rtoken) return;       // session changed meanwhile
                if (data && data.expired) {
                    remoteExpired();
                    return;
                }
                renderRemoteInfo(data);
            })
            .catch(function () {
                remotePollBusy = false;
                // Offline for a beat: keep the panel as-is, the next beat retries.
            });
    }

    function remoteUnlock() {
        var raw = normalizeRemoteCode(remCodeInput.value);
        if (raw.length !== 8) {
            showRemoteError(t("remote.needCode"));
            return;
        }
        showRemoteError("");
        btnRemoteUnlock.disabled = true;
        fetchWithTimeout("/api/remote/unlock?code=" + encodeURIComponent(raw),
            { method: "POST" }, 10000)
            .then(function (r) {
                return r.json().catch(function () { return null; }).then(function (data) {
                    return { status: r.status, data: data };
                });
            })
            .then(function (res) {
                btnRemoteUnlock.disabled = false;
                if (res.status === 200 && res.data && res.data.rtoken) {
                    rtoken = res.data.rtoken;
                    storeWrite(RTOKEN_KEY, rtoken);
                    remCodeInput.value = "";
                    showRemoteError("");
                    syncRemotePage();
                } else if (res.status === 403) {
                    showRemoteError(t("remote.invalid"));
                } else if (res.status === 429) {
                    showRemoteError(t("remote.tooMany"));
                } else {
                    showRemoteError(t("remote.offline"));
                }
            })
            .catch(function () {
                btnRemoteUnlock.disabled = false;
                showRemoteError(t("remote.offline"));
            });
    }

    function captureRemoteScreen(monitor) {
        if (!rtoken || remoteShotBusy) return;
        remoteShotBusy = true;
        remShotStatus.textContent = t("remote.capturing", String(monitor));
        remShotStatus.classList.remove("error");
        remShotStatus.style.display = "";
        fetchWithTimeout("/api/remote/screenshot?rtoken=" + encodeURIComponent(rtoken) +
            "&monitor=" + encodeURIComponent(String(monitor)), { method: "POST" }, 20000)
            .then(function (r) {
                if (r.status === 401 || r.status === 403) return { expired: true };
                if (!r.ok) return { failed: r.status };
                return r.blob().then(function (blob) { return { blob: blob }; });
            })
            .then(function (res) {
                remoteShotBusy = false;
                if (res.expired) {
                    remShotStatus.style.display = "none";
                    remoteExpired();
                    return;
                }
                if (!res.blob || !res.blob.size) {
                    remShotStatus.textContent = t("remote.screenError");
                    remShotStatus.classList.add("error");
                    return;
                }
                if (remoteShotUrl) {
                    try { URL.revokeObjectURL(remoteShotUrl); } catch (e) { /* ignore */ }
                }
                remoteShotUrl = URL.createObjectURL(res.blob);
                remShot.src = remoteShotUrl;
                remShot.alt = t("remote.shotAlt", String(monitor));
                remShotSave.href = remoteShotUrl;
                remShotSave.setAttribute("download", "screen-" + monitor + ".png");
                remShotStatus.style.display = "none";
                remShotWrap.style.display = "";
            })
            .catch(function () {
                remoteShotBusy = false;
                remShotStatus.textContent = t("remote.offline");
                remShotStatus.classList.add("error");
            });
    }

    function remoteDestParam() {
        var ids = remoteDestIds();
        return ids.join(",");
    }

    function selectedRemoteFiles() {
        var files = [];
        if (!remFileInput.files) return files;
        for (var i = 0; i < remFileInput.files.length; i++) files.push(remFileInput.files[i]);
        return files;
    }

    function refreshRemoteFileLabel() {
        var files = selectedRemoteFiles();
        if (!files.length) {
            remFileName.textContent = t("remote.noFile");
            return;
        }
        if (files.length === 1) {
            remFileName.textContent = files[0].name + " \u00b7 " + formatSize(files[0].size);
            return;
        }
        var total = 0;
        for (var i = 0; i < files.length; i++) total += files[i].size;
        remFileName.textContent = t("remote.filesSelected", String(files.length)) +
            " \u00b7 " + formatSize(total);
    }

    function remoteUploadErrorText(status, data) {
        if (status === 400 && data && data.error) return String(data.error);
        if (status === 429) return t("files.rateLimited");
        return t("remote.uploadError") + " (" + status + ")";
    }

    // One file, chunked like the regular upload but scoped by rtoken and
    // carrying the destination ids the phone picked. An optional
    // onProgress(pct, name) callback redirects the progress UI (the live
    // viewer's review sheet has its own bar).
    function uploadRemoteFile(file, destParam, rtokenAtStart, onProgress) {
        return new Promise(function (resolve, reject) {
            var uploadId = makeUploadId();
            var committed = 0;
            var attempts = 0;
            var resyncs = 0;

            function fail(status, data) {
                reject({ status: status, data: data });
            }

            function sendSlice() {
                if (rtoken !== rtokenAtStart) {
                    reject({ expired: true });
                    return;
                }
                var end = Math.min(committed + REMOTE_SLICE_SIZE, file.size);
                var isLast = end === file.size ? 1 : 0;
                var slice = file.slice(committed, end);
                var form = new FormData();
                form.append("file", slice, file.name);

                var xhr = new XMLHttpRequest();
                xhr.upload.addEventListener("progress", function (e) {
                    if (!e.lengthComputable) return;
                    var overall = committed + e.loaded;
                    var pct = file.size > 0
                        ? Math.min(100, Math.round((overall / file.size) * 100))
                        : 100;
                    if (typeof onProgress === "function") {
                        onProgress(pct, file.name);
                        return;
                    }
                    showRemoteUploadStatus(t("remote.sending", file.name, String(pct)), false);
                    remProgress.style.display = "";
                    remProgressBar.style.width = pct + "%";
                });
                xhr.addEventListener("load", function () {
                    var resp = null;
                    try { resp = JSON.parse(xhr.responseText); } catch (err) { resp = null; }
                    if (xhr.status === 401 || xhr.status === 403) {
                        reject({ expired: true });
                        return;
                    }
                    if (xhr.status === 409) {
                        resyncs++;
                        if (resyncs >= 3) {
                            fail(409, resp);
                            return;
                        }
                        committed = (resp && typeof resp.size === "number") ? resp.size : 0;
                        sendSlice();
                        return;
                    }
                    if (xhr.status === 200 && resp && resp.success) {
                        attempts = 0;
                        resyncs = 0;
                        if (isLast) {
                            resolve(resp);
                            return;
                        }
                        if (typeof resp.size !== "number") {
                            fail(200, resp);
                            return;
                        }
                        committed = resp.size;
                        sendSlice();
                        return;
                    }
                    var retryable = xhr.status === 400 || xhr.status === 408 ||
                        xhr.status === 429 || xhr.status >= 500;
                    if (retryable && attempts < 3) {
                        attempts++;
                        setTimeout(sendSlice, xhr.status === 429 ? 3000 : 1000);
                        return;
                    }
                    fail(xhr.status, resp);
                });
                xhr.addEventListener("error", function () {
                    if (attempts < 3) {
                        attempts++;
                        setTimeout(sendSlice, 1000);
                        return;
                    }
                    reject({ network: true });
                });
                xhr.open("POST", "/api/remote/upload?rtoken=" + encodeURIComponent(rtokenAtStart) +
                    "&upload=" + uploadId +
                    "&name=" + encodeURIComponent(file.name) +
                    "&offset=" + committed +
                    "&total=" + file.size +
                    "&last=" + isLast +
                    "&dest=" + encodeURIComponent(destParam));
                xhr.send(form);
            }
            sendSlice();
        });
    }

    function startRemoteUpload() {
        if (!rtoken || remoteUploading) return;
        var files = selectedRemoteFiles();
        if (!files.length) {
            showRemoteUploadStatus(t("remote.chooseFile"), true);
            return;
        }
        var destParam = remoteDestParam();
        if (!destParam) {
            showRemoteUploadStatus(t("remote.chooseOne"), true);
            return;
        }
        remoteUploading = true;
        btnRemoteUpload.disabled = true;
        showRemoteUploadStatus("", false);
        remProgress.style.display = "";
        remProgressBar.style.width = "0%";
        var tokenAtStart = rtoken;
        var copies = 0;
        var index = 0;

        function next() {
            if (index >= files.length) {
                remoteUploading = false;
                btnRemoteUpload.disabled = false;
                remProgressBar.style.width = "100%";
                showRemoteUploadStatus(t("remote.sent", String(copies)), false);
                return;
            }
            var file = files[index++];
            remProgressBar.style.width = "0%";
            showRemoteUploadStatus(t("remote.sending", file.name, "0"), false);
            uploadRemoteFile(file, destParam, tokenAtStart)
                .then(function (resp) {
                    copies += (resp.destinations && resp.destinations.length) || 1;
                    next();
                })
                .catch(function (err) {
                    remoteUploading = false;
                    btnRemoteUpload.disabled = false;
                    remProgress.style.display = "none";
                    var errStatus = err && err.status;
                    if (err && err.expired) {
                        remoteExpired();
                    } else if (err && err.network) {
                        showRemoteUploadStatus(t("remote.offline"), true);
                    } else if (errStatus === 401 || errStatus === 403) {
                        remoteExpired();
                    } else {
                        showRemoteUploadStatus(
                            remoteUploadErrorText(errStatus, err && err.data), true);
                    }
                });
        }
        next();
    }

    // --- Live screen viewer -------------------------------------------
    function streamTimestamp() {
        var d = new Date();
        var pad = function (n) { return (n < 10 ? "0" : "") + n; };
        return d.getFullYear() + pad(d.getMonth() + 1) + pad(d.getDate()) + "-" +
            pad(d.getHours()) + pad(d.getMinutes()) + pad(d.getSeconds());
    }

    function streamFeedUrl(monitor, hq) {
        return "/api/remote/stream?rtoken=" + encodeURIComponent(rtoken) +
            "&monitor=" + encodeURIComponent(String(monitor)) +
            (hq ? "&hq=1" : "") +
            "&t=" + Date.now();
    }

    function flashStreamLiveText(message) {
        if (!remStreamLiveText) return;
        remStreamLiveText.textContent = message;
        if (remoteStreamFlashTimer) window.clearTimeout(remoteStreamFlashTimer);
        remoteStreamFlashTimer = window.setTimeout(function () {
            remoteStreamFlashTimer = 0;
            if (remoteStreamOpen && !remoteStreamReviewMode) {
                remStreamLiveText.textContent = t("remote.live");
            }
        }, 2800);
    }

    function setStreamBarOpen(open) {
        remoteStreamBarOpen = !!open;
        if (remStreamBar) remStreamBar.classList.toggle("hidden", !remoteStreamBarOpen);
        if (remStream) remStream.classList.toggle("bar-open", remoteStreamBarOpen);
        if (remStreamArrow) {
            remStreamArrow.setAttribute("aria-expanded", remoteStreamBarOpen ? "true" : "false");
            var label = t(remoteStreamBarOpen ? "remote.hideControls" : "remote.showControls");
            remStreamArrow.setAttribute("aria-label", label);
            remStreamArrow.title = label;
            var glyph = remStreamArrow.querySelector(".remote-stream-arrow-glyph");
            if (glyph) glyph.innerHTML = remoteStreamBarOpen ? "&#8250;" : "&#8249;";
        }
    }

    function clearStreamBarTimer() {
        if (remoteStreamBarTimer) {
            window.clearTimeout(remoteStreamBarTimer);
            remoteStreamBarTimer = 0;
        }
    }

    function scheduleStreamBarHide() {
        clearStreamBarTimer();
        if (!remoteStreamOpen || remoteStreamReviewMode) return;
        remoteStreamBarTimer = window.setTimeout(function () {
            remoteStreamBarTimer = 0;
            if (remoteStreamOpen && !remoteStreamReviewMode) setStreamBarOpen(false);
        }, 4500);
    }

    function toggleStreamBar() {
        if (!remoteStreamOpen || remoteStreamReviewMode) return;
        setStreamBarOpen(!remoteStreamBarOpen);
        if (remoteStreamBarOpen) scheduleStreamBarHide();
        else clearStreamBarTimer();
    }

    function startRemoteStreamFeed(hq) {
        if (!remoteStreamOpen || !remStreamImg) return;
        remoteStreamExpectFeed = true;
        if (remStreamLiveText) remStreamLiveText.textContent = t("remote.live");
        remStreamImg.src = streamFeedUrl(remoteStreamMonitor, !!hq);
    }

    function stopRemoteStreamFeed() {
        remoteStreamExpectFeed = false;
        if (remStreamImg) remStreamImg.removeAttribute("src");
    }

    function updateStreamControlLabels() {
        if (!btnStreamRec) return;
        var recording = remoteStreamRecState === "recording";
        var label = t(recording ? "remote.stopRecord" : "remote.record");
        btnStreamRec.setAttribute("aria-label", label);
        btnStreamRec.title = label;
        btnStreamRec.classList.toggle("recording", recording);
        btnStreamRec.disabled = remoteStreamRecState !== "idle" &&
            remoteStreamRecState !== "recording";
        if (btnStreamShot) {
            btnStreamShot.disabled = remoteStreamRecState !== "idle" || remoteStreamPendingShot;
        }
    }

    function streamRecordElapsed() {
        if (!remoteStreamRecStartedAt) return "00:00";
        var s = Math.max(0, Math.floor((Date.now() - remoteStreamRecStartedAt) / 1000));
        var m = Math.floor(s / 60);
        var ss = s % 60;
        return (m < 10 ? "0" : "") + m + ":" + (ss < 10 ? "0" : "") + ss;
    }

    function updateStreamRecTimer() {
        if (remStreamRecTime) remStreamRecTime.textContent = streamRecordElapsed();
    }

    function stopStreamDrawLoop() {
        if (remoteStreamDrawRaf) {
            window.cancelAnimationFrame(remoteStreamDrawRaf);
            remoteStreamDrawRaf = 0;
        }
    }

    function startStreamDrawLoop() {
        if (remoteStreamDrawRaf) return;
        var draw = function () {
            remoteStreamDrawRaf = window.requestAnimationFrame(draw);
            if (!remoteStreamCanvas || !remStreamImg) return;
            if (!remStreamImg.complete || !remStreamImg.naturalWidth || !remStreamImg.naturalHeight) return;
            var cw = remStreamImg.naturalWidth;
            var ch = remStreamImg.naturalHeight;
            if (remoteStreamCanvas.width !== cw || remoteStreamCanvas.height !== ch) {
                remoteStreamCanvas.width = cw;
                remoteStreamCanvas.height = ch;
            }
            var ctx = remoteStreamCanvas.getContext("2d");
            if (!ctx) return;
            try {
                ctx.drawImage(remStreamImg, 0, 0, cw, ch);
            } catch (e) {
                /* frame not ready */
            }
        };
        remoteStreamDrawRaf = window.requestAnimationFrame(draw);
    }

    function pickStreamMime() {
        if (typeof window.MediaRecorder === "undefined") return "";
        if (typeof HTMLCanvasElement === "undefined" ||
            typeof HTMLCanvasElement.prototype.captureStream !== "function") {
            return "";
        }
        if (typeof window.MediaRecorder.isTypeSupported !== "function") return "";
        var candidates = ["video/webm;codecs=vp9", "video/webm;codecs=vp8",
            "video/webm", "video/mp4"];
        for (var i = 0; i < candidates.length; i++) {
            try {
                if (window.MediaRecorder.isTypeSupported(candidates[i])) return candidates[i];
            } catch (e) {
                /* try next */
            }
        }
        return "";
    }

    // ---- WebM repair ------------------------------------------------
    // MediaRecorder WebM blobs carry an unknown Segment size, no Duration
    // in Info and no Cues. Players then show no usable timeline and grey
    // out the seek bar ("can watch, cannot jump"). Rebuild the tiny EBML
    // header around the existing clusters, in memory, with a finite
    // Duration, a SeekHead and one CuePoint per cluster.
    var WEBM_BYTES = {
        ebml: [0x1a, 0x45, 0xdf, 0xa3],
        segment: [0x18, 0x53, 0x80, 0x67],
        seekHead: [0x11, 0x4d, 0x9b, 0x74],
        info: [0x15, 0x49, 0xa9, 0x66],
        tracks: [0x16, 0x54, 0xae, 0x6b],
        cluster: [0x1f, 0x43, 0xb6, 0x75],
        cues: [0x1c, 0x53, 0xbb, 0x6b],
        seek: [0x4d, 0xbb],
        seekId: [0x53, 0xab],
        seekPos: [0x53, 0xac],
        timecodeScale: [0x2a, 0xd7, 0xb1],
        duration: [0x44, 0x89],
        timecode: [0xe7],
        trackEntry: [0xae],
        trackNumber: [0xd7],
        cuePoint: [0xbb],
        cueTime: [0xb3],
        cueTrackPositions: [0xb7],
        cueTrack: [0xf7],
        cueClusterPos: [0xf1]
    };
    var WEBM_NUM = {
        ebml: 0x1a45dfa3,
        segment: 0x18538067,
        seekHead: 0x114d9b74,
        info: 0x1549a966,
        tracks: 0x1654ae6b,
        cluster: 0x1f43b675,
        cues: 0x1c53bb6b,
        timecodeScale: 0x2ad7b1,
        duration: 0x4489,
        timecode: 0xe7,
        simpleBlock: 0xa3,
        trackEntry: 0xae,
        trackNumber: 0xd7
    };

    function webmReadVint(data, pos) {
        var first = data[pos];
        if (!first) return null;
        var len = 1;
        var mask = 0x80;
        while (len <= 8 && !(first & mask)) {
            mask >>= 1;
            len++;
        }
        if (len > 8) return null;
        var value = first & (mask - 1);
        var allOnes = value === (mask - 1);
        for (var i = 1; i < len; i++) {
            var b = data[pos + i];
            if (b !== 0xff) allOnes = false;
            value = value * 256 + b;
        }
        return { length: len, value: value, unknown: allOnes };
    }

    function webmReadId(data, pos) {
        var first = data[pos];
        if (!first) return null;
        var len = 1;
        var mask = 0x80;
        while (len <= 4 && !(first & mask)) {
            mask >>= 1;
            len++;
        }
        if (len > 4) return null;
        var value = 0;
        for (var i = 0; i < len; i++) value = value * 256 + data[pos + i];
        return { value: value, length: len };
    }

    function webmHeaderAt(data, pos, limit) {
        if (pos >= limit) return null;
        var id = webmReadId(data, pos);
        if (!id || pos + id.length >= limit) return null;
        var size = webmReadVint(data, pos + id.length);
        if (!size) return null;
        var dataStart = pos + id.length + size.length;
        if (dataStart > limit) return null;
        var end = size.unknown ? limit : dataStart + size.value;
        if (end > limit) return null;
        return {
            id: id.value,
            start: pos,
            dataStart: dataStart,
            end: end,
            size: size.value,
            unknown: size.unknown
        };
    }

    function webmReadUint(data, start, end) {
        var v = 0;
        for (var i = start; i < end; i++) v = v * 256 + data[i];
        return v;
    }

    function webmConcat(parts) {
        var total = 0;
        for (var i = 0; i < parts.length; i++) total += parts[i].length;
        var out = new Uint8Array(total);
        var off = 0;
        for (var j = 0; j < parts.length; j++) {
            out.set(parts[j], off);
            off += parts[j].length;
        }
        return out;
    }

    function webmSizeBytes(value, fixedLen) {
        var len = fixedLen || 1;
        if (!fixedLen) {
            while (len < 8 && value >= Math.pow(2, 7 * len) - 1) len++;
        }
        var out = new Uint8Array(len);
        var v = Math.floor(value);
        for (var i = len - 1; i >= 0; i--) {
            out[i] = v % 256;
            v = Math.floor(v / 256);
        }
        out[0] = out[0] | (0x80 >> (len - 1));
        return out;
    }

    function webmUintBytes(value, fixedLen) {
        var len = fixedLen || 1;
        var v = Math.floor(value);
        if (!fixedLen) {
            var probe = v;
            while (probe >= 256 && len < 8) {
                len++;
                probe = Math.floor(probe / 256);
            }
        }
        var out = new Uint8Array(len);
        var cur = v;
        for (var i = len - 1; i >= 0; i--) {
            out[i] = cur % 256;
            cur = Math.floor(cur / 256);
        }
        return out;
    }

    function webmElem(idBytes, payload) {
        var size = webmSizeBytes(payload.length);
        var out = new Uint8Array(idBytes.length + size.length + payload.length);
        out.set(idBytes, 0);
        out.set(size, idBytes.length);
        out.set(payload, idBytes.length + size.length);
        return out;
    }

    function webmUintElem(idBytes, value, fixedLen) {
        return webmElem(idBytes, webmUintBytes(value, fixedLen));
    }

    function webmFloat64Elem(idBytes, value) {
        var bytes = new Uint8Array(8);
        new DataView(bytes.buffer).setFloat64(0, value, false);
        return webmElem(idBytes, bytes);
    }

    function webmClusterEnd(data, start, end) {
        var pos = start;
        while (pos < end) {
            var h = webmHeaderAt(data, pos, end);
            if (!h) return end;
            if (h.id === WEBM_NUM.cluster ||
                h.id === WEBM_NUM.cues ||
                h.id === WEBM_NUM.seekHead) {
                return pos;
            }
            if (h.unknown || h.end <= pos) return end;
            pos = h.end;
        }
        return end;
    }

    function webmClusterInfo(data, start, end) {
        var timecode = 0;
        var maxTs = 0;
        var pos = start;
        while (pos < end) {
            var h = webmHeaderAt(data, pos, end);
            if (!h || h.unknown || h.end <= pos) break;
            if (h.id === WEBM_NUM.timecode) {
                timecode = webmReadUint(data, h.dataStart, h.end);
            } else if (h.id === WEBM_NUM.simpleBlock) {
                var track = webmReadVint(data, h.dataStart);
                if (track && h.dataStart + track.length + 2 <= h.end) {
                    var at = h.dataStart + track.length;
                    var rel = (data[at] << 8) | data[at + 1];
                    if (rel & 0x8000) rel -= 0x10000;
                    var ts = timecode + rel;
                    if (ts > maxTs) maxTs = ts;
                }
            }
            pos = h.end;
        }
        if (maxTs < timecode) maxTs = timecode;
        return { timecode: timecode, maxTs: maxTs };
    }

    function webmTrackNumber(data, el) {
        if (!el) return 1;
        var pos = el.dataStart;
        while (pos < el.end) {
            var h = webmHeaderAt(data, pos, el.end);
            if (!h || h.unknown || h.end <= pos) break;
            if (h.id === WEBM_NUM.trackEntry) {
                var inner = h.dataStart;
                while (inner < h.end) {
                    var kh = webmHeaderAt(data, inner, h.end);
                    if (!kh || kh.unknown || kh.end <= inner) break;
                    if (kh.id === WEBM_NUM.trackNumber) {
                        return webmReadUint(data, kh.dataStart, kh.end) || 1;
                    }
                    inner = kh.end;
                }
                return 1;
            }
            pos = h.end;
        }
        return 1;
    }

    function webmBuildSeekHead(infoOff, tracksOff, cuesOff) {
        var defs = [
            [WEBM_BYTES.info, infoOff],
            [WEBM_BYTES.tracks, tracksOff],
            [WEBM_BYTES.cues, cuesOff]
        ];
        var seeks = [];
        for (var i = 0; i < defs.length; i++) {
            var body = webmConcat([
                webmElem(WEBM_BYTES.seekId, new Uint8Array(defs[i][0])),
                webmUintElem(WEBM_BYTES.seekPos, defs[i][1], 4)
            ]);
            seeks.push(webmElem(WEBM_BYTES.seek, body));
        }
        return webmElem(WEBM_BYTES.seekHead, webmConcat(seeks));
    }

    function webmBlobToArrayBuffer(blob) {
        if (typeof blob.arrayBuffer === "function") return blob.arrayBuffer();
        return new window.Promise(function (resolve, reject) {
            var reader = new window.FileReader();
            reader.onload = function () { resolve(reader.result); };
            reader.onerror = function () { reject(reader.error || new Error("read failed")); };
            reader.readAsArrayBuffer(blob);
        });
    }

    function fixWebmDuration(blob, elapsedMs) {
        return webmBlobToArrayBuffer(blob).then(function (buffer) {
            var data = new Uint8Array(buffer);
            var ebml = webmHeaderAt(data, 0, data.length);
            if (!ebml || ebml.id !== WEBM_NUM.ebml || ebml.unknown) {
                throw new Error("not webm");
            }
            var segment = webmHeaderAt(data, ebml.end, data.length);
            if (!segment || segment.id !== WEBM_NUM.segment) throw new Error("no segment");
            var segEnd = segment.unknown ? data.length : segment.end;
            var infoEl = null;
            var tracksEl = null;
            var clusters = [];
            var pos = segment.dataStart;
            while (pos < segEnd) {
                var h = webmHeaderAt(data, pos, segEnd);
                if (!h) break;
                if (h.id === WEBM_NUM.cluster) {
                    var payloadStart = h.dataStart;
                    var payloadEnd = h.unknown
                        ? webmClusterEnd(data, payloadStart, segEnd)
                        : h.end;
                    var ci = webmClusterInfo(data, payloadStart, payloadEnd);
                    clusters.push({
                        start: payloadStart,
                        end: payloadEnd,
                        timecode: ci.timecode,
                        maxTs: ci.maxTs
                    });
                    pos = payloadEnd > pos ? payloadEnd : segEnd;
                    continue;
                }
                if (h.unknown || h.end <= pos) break;
                if (h.id === WEBM_NUM.info) infoEl = h;
                else if (h.id === WEBM_NUM.tracks) tracksEl = h;
                pos = h.end;
            }
            if (!infoEl || !tracksEl || !clusters.length) throw new Error("incomplete webm");

            var scale = 1000000;
            var infoParts = [];
            var ipos = infoEl.dataStart;
            while (ipos < infoEl.end) {
                var ih = webmHeaderAt(data, ipos, infoEl.end);
                if (!ih || ih.unknown || ih.end <= ipos) break;
                if (ih.id === WEBM_NUM.timecodeScale) {
                    scale = webmReadUint(data, ih.dataStart, ih.end) || scale;
                }
                if (ih.id !== WEBM_NUM.duration) {
                    infoParts.push(data.subarray(ih.start, ih.end));
                }
                ipos = ih.end;
            }
            var maxTs = 0;
            for (var c = 0; c < clusters.length; c++) {
                if (clusters[c].maxTs > maxTs) maxTs = clusters[c].maxTs;
            }
            var elapsedTicks = (Number(elapsedMs) || 0) * 1000000 / scale;
            var contentTicks = maxTs + 1 + 33 * 1000000 / scale;
            var durationTicks = Math.max(elapsedTicks, contentTicks);
            infoParts.push(webmFloat64Elem(WEBM_BYTES.duration, durationTicks));
            var infoElem = webmElem(WEBM_BYTES.info, webmConcat(infoParts));
            var tracksElem = data.subarray(tracksEl.start, tracksEl.end);

            var clusterElems = [];
            var clusterOffsets = [];
            for (var k = 0; k < clusters.length; k++) {
                var payload = data.subarray(clusters[k].start, clusters[k].end);
                clusterElems.push(webmElem(WEBM_BYTES.cluster, payload));
                clusterOffsets.push(0);
            }

            // SeekHead size is constant: fixed 4-byte positions, three entries.
            var seekHeadLen = webmBuildSeekHead(0, 0, 0).length;
            var infoOff = seekHeadLen;
            var tracksOff = infoOff + infoElem.length;
            var clustersOff = tracksOff + tracksElem.length;
            var running = clustersOff;
            for (var m = 0; m < clusterElems.length; m++) {
                clusterOffsets[m] = running;
                running += clusterElems[m].length;
            }
            var cuesOff = running;
            var seekHead = webmBuildSeekHead(infoOff, tracksOff, cuesOff);
            if (seekHead.length !== seekHeadLen) throw new Error("seekhead shifted");

            var trackNo = webmTrackNumber(data, tracksEl);
            var cuePoints = [];
            for (var q = 0; q < clusters.length; q++) {
                var posBody = webmConcat([
                    webmUintElem(WEBM_BYTES.cueTrack, trackNo),
                    webmUintElem(WEBM_BYTES.cueClusterPos, clusterOffsets[q])
                ]);
                cuePoints.push(webmElem(WEBM_BYTES.cuePoint, webmConcat([
                    webmUintElem(WEBM_BYTES.cueTime, clusters[q].timecode),
                    webmElem(WEBM_BYTES.cueTrackPositions, posBody)
                ])));
            }
            var cuesElem = webmElem(WEBM_BYTES.cues, webmConcat(cuePoints));

            var segPayload = webmConcat([seekHead, infoElem, tracksElem]
                .concat(clusterElems, [cuesElem]));
            var segHeader = webmConcat([
                new Uint8Array(WEBM_BYTES.segment),
                webmSizeBytes(segPayload.length, 8)
            ]);
            var out = webmConcat([
                data.subarray(0, segment.start),
                segHeader,
                segPayload
            ]);
            return new Blob([out], { type: "video/webm" });
        });
    }

    function releaseStreamRecorder() {
        if (remoteStreamRecTimer) {
            window.clearInterval(remoteStreamRecTimer);
            remoteStreamRecTimer = 0;
        }
        stopStreamDrawLoop();
        if (remoteStreamCanvasStream) {
            try {
                var tracks = remoteStreamCanvasStream.getTracks ? remoteStreamCanvasStream.getTracks() : [];
                for (var i = 0; i < tracks.length; i++) {
                    try { tracks[i].stop(); } catch (e) { /* ignore */ }
                }
            } catch (e) {
                /* ignore */
            }
        }
        remoteStreamCanvasStream = null;
        remoteStreamCanvas = null;
        remoteStreamRecorder = null;
        remoteStreamRecState = "idle";
        remoteStreamRecStartedAt = 0;
    }

    function finishRecordingReview(blob, name, session) {
        if (session !== remoteStreamSession || !remoteStreamOpen || remoteStreamReviewMode) return;
        remoteStreamRecState = "idle";
        updateStreamControlLabels();
        enterStreamReview("recording", blob, name);
    }

    function finishRemoteRecording() {
        var failed = remoteStreamRecFailed;
        var chunks = remoteStreamRecChunks;
        var mime = remoteStreamRecMime;
        var monitor = remoteStreamMonitor;
        var session = remoteStreamSession;
        var elapsedMs = remoteStreamRecStartedAt
            ? Math.max(0, Date.now() - remoteStreamRecStartedAt) : 0;
        remoteStreamRecFailed = false;
        remoteStreamRecChunks = [];
        releaseStreamRecorder();
        if (remStreamRec) remStreamRec.style.display = "none";
        if (!remoteStreamOpen || remoteStreamReviewMode) {
            updateStreamControlLabels();
            return;   // discarded on close
        }
        var blob = null;
        if (!failed) {
            try {
                blob = new Blob(chunks, { type: mime || "video/webm" });
            } catch (e) {
                blob = null;
            }
        }
        if (failed || !blob || !blob.size) {
            updateStreamControlLabels();
            enterStreamReview("error", null, "", t("remote.recordFailed"));
            return;
        }
        remoteStreamRecState = "processing";
        updateStreamControlLabels();
        var ext = /mp4/i.test(blob.type || mime || "") ? "mp4" : "webm";
        var name = "screen-" + monitor + "-" + streamTimestamp() + "." + ext;
        if (ext !== "webm") {
            finishRecordingReview(blob, name, session);
            return;
        }
        fixWebmDuration(blob, elapsedMs)
            .then(function (fixed) {
                finishRecordingReview(fixed && fixed.size ? fixed : blob, name, session);
            })
            .catch(function () {
                finishRecordingReview(blob, name, session);
            });
    }

    function restorePreviewAfterRecordingFailure(message) {
        releaseStreamRecorder();
        updateStreamControlLabels();
        if (remoteStreamOpen && !remoteStreamReviewMode) startRemoteStreamFeed(false);
        flashStreamLiveText(message);
    }

    function failRemoteRecordingStart(session, message) {
        if (session !== remoteStreamSession || !remoteStreamOpen ||
            remoteStreamReviewMode || remoteStreamRecState !== "preparing") return;
        restorePreviewAfterRecordingFailure(message);
    }

    function waitForStreamCleared(session) {
        return new window.Promise(function (resolve) {
            var started = Date.now();
            function poll() {
                if (session !== remoteStreamSession || !remoteStreamOpen ||
                    remoteStreamRecState !== "preparing") { return resolve(false); }
                if (!remStreamImg || remStreamImg.naturalWidth === 0 ||
                    Date.now() - started > 500) return resolve(true);
                window.setTimeout(poll, 20);
            }
            poll();
        });
    }

    function waitForStreamFrame(session) {
        return new window.Promise(function (resolve) {
            var started = Date.now();
            function poll() {
                if (session !== remoteStreamSession || !remoteStreamOpen ||
                    remoteStreamRecState !== "preparing") return resolve(false);
                if (remStreamImg && remStreamImg.naturalWidth > 0 &&
                    remStreamImg.naturalHeight > 0) {
                    window.requestAnimationFrame(function () {
                        window.requestAnimationFrame(function () {
                            if (session !== remoteStreamSession || !remoteStreamOpen ||
                                remoteStreamRecState !== "preparing") return resolve(false);
                            resolve(true);
                        });
                    });
                    return;
                }
                if (Date.now() - started > 8000) return resolve(false);
                window.setTimeout(poll, 25);
            }
            poll();
        });
    }

    function beginRemoteRecording(session) {
        if (session !== remoteStreamSession || !remoteStreamOpen ||
            remoteStreamReviewMode || remoteStreamRecState !== "preparing") return;
        if (!remStreamImg || !remStreamImg.naturalWidth || !remStreamImg.naturalHeight) {
            failRemoteRecordingStart(session, t("remote.recordFailed"));
            return;
        }
        var canvas = document.createElement("canvas");
        canvas.width = remStreamImg.naturalWidth;
        canvas.height = remStreamImg.naturalHeight;
        var ctx = canvas.getContext("2d");
        if (ctx) {
            try { ctx.drawImage(remStreamImg, 0, 0, canvas.width, canvas.height); } catch (e) { /* ignore */ }
        }
        var canvasStream;
        try {
            canvasStream = canvas.captureStream(60);
        } catch (e) {
            failRemoteRecordingStart(session, t("remote.recordingUnsupported"));
            return;
        }
        var mime = pickStreamMime();
        var recorder = null;
        // The HQ feed is already 1920px-class; give the second encode
        // enough bitrate to keep desktop text and gradients crisp.
        var opts = { videoBitsPerSecond: 14000000, videoKeyFrameIntervalDuration: 1000 };
        if (mime) opts.mimeType = mime;
        try {
            recorder = new window.MediaRecorder(canvasStream, opts);
        } catch (e1) {
            var opts2 = { videoBitsPerSecond: 14000000 };
            if (mime) opts2.mimeType = mime;
            try {
                recorder = new window.MediaRecorder(canvasStream, opts2);
            } catch (e2) {
                try {
                    recorder = mime
                        ? new window.MediaRecorder(canvasStream, { mimeType: mime })
                        : new window.MediaRecorder(canvasStream);
                } catch (e3) {
                    recorder = null;
                }
            }
        }
        if (!recorder) {
            try {
                var lostTracks = canvasStream.getTracks();
                for (var ti = 0; ti < lostTracks.length; ti++) lostTracks[ti].stop();
            } catch (e4) { /* ignore */ }
            failRemoteRecordingStart(session, t("remote.recordingUnsupported"));
            return;
        }
        remoteStreamCanvas = canvas;
        remoteStreamCanvasStream = canvasStream;
        remoteStreamRecorder = recorder;
        remoteStreamRecChunks = [];
        remoteStreamRecFailed = false;
        remoteStreamRecMime = recorder.mimeType || mime || "video/webm";
        remoteStreamRecState = "recording";
        remoteStreamRecStartedAt = Date.now();
        if (remoteStreamFlashTimer) {
            window.clearTimeout(remoteStreamFlashTimer);
            remoteStreamFlashTimer = 0;
        }
        if (remStreamLiveText) remStreamLiveText.textContent = t("remote.live");
        recorder.ondataavailable = function (e) {
            if (e.data && e.data.size) remoteStreamRecChunks.push(e.data);
        };
        recorder.onerror = function () {
            remoteStreamRecFailed = true;
            if (remoteStreamRecorder && remoteStreamRecorder.state !== "inactive") {
                try {
                    remoteStreamRecorder.stop();
                } catch (e) {
                    finishRemoteRecording();
                }
            } else {
                finishRemoteRecording();
            }
        };
        recorder.onstop = function () { finishRemoteRecording(); };
        try {
            recorder.start(250);
        } catch (e) {
            remoteStreamRecFailed = false;
            remoteStreamRecChunks = [];
            restorePreviewAfterRecordingFailure(t("remote.recordingUnsupported"));
            return;
        }
        startStreamDrawLoop();
        updateStreamRecTimer();
        if (remStreamRec) remStreamRec.style.display = "";
        remoteStreamRecTimer = window.setInterval(updateStreamRecTimer, 500);
        updateStreamControlLabels();
        scheduleStreamBarHide();
    }

    function startRemoteRecording() {
        if (!remoteStreamOpen || remoteStreamReviewMode || remoteStreamRecState !== "idle") return;
        if (!remStreamImg || typeof window.MediaRecorder === "undefined" ||
            typeof HTMLCanvasElement === "undefined" ||
            typeof HTMLCanvasElement.prototype.captureStream !== "function") {
            flashStreamLiveText(t("remote.recordingUnsupported"));
            return;
        }
        var session = remoteStreamSession;
        remoteStreamRecState = "preparing";
        updateStreamControlLabels();
        // Close the smooth preview feed, then reopen the monitor with the
        // sharper recording profile before MediaRecorder starts.
        remoteStreamExpectFeed = false;
        remStreamImg.removeAttribute("src");
        waitForStreamCleared(session).then(function (cleared) {
            if (!cleared) return false;
            startRemoteStreamFeed(true);
            flashStreamLiveText(t("remote.recordStarting"));
            return waitForStreamFrame(session);
        }).then(function (ready) {
            if (ready === false) {
                failRemoteRecordingStart(session, t("remote.recordFailed"));
                return;
            }
            beginRemoteRecording(session);
        }).catch(function () {
            failRemoteRecordingStart(session, t("remote.recordFailed"));
        });
    }

    function stopRemoteRecording() {
        if (remoteStreamRecState !== "recording" || !remoteStreamRecorder) return;
        remoteStreamRecState = "stopping";
        updateStreamControlLabels();
        try {
            if (remoteStreamRecorder.state !== "inactive") remoteStreamRecorder.stop();
            else finishRemoteRecording();
        } catch (e) {
            finishRemoteRecording();
        }
    }

    function toggleRemoteRecording() {
        if (remoteStreamRecState === "recording") stopRemoteRecording();
        else if (remoteStreamRecState === "idle") startRemoteRecording();
    }

    function captureRemoteStreamShot() {
        if (!remoteStreamOpen || remoteStreamReviewMode || remoteStreamPendingShot) return;
        if (remoteStreamRecState !== "idle") return;
        var session = remoteStreamSession;
        remoteStreamPendingShot = true;
        updateStreamControlLabels();
        if (remStreamLiveText) {
            remStreamLiveText.textContent = t("remote.capturing", String(remoteStreamMonitor));
        }
        fetchWithTimeout("/api/remote/screenshot?rtoken=" + encodeURIComponent(rtoken) +
            "&monitor=" + encodeURIComponent(String(remoteStreamMonitor)),
            { method: "POST" }, 20000)
            .then(function (r) {
                if (r.status === 401 || r.status === 403) return { expired: true };
                if (!r.ok) return { failed: r.status };
                return r.blob().then(function (blob) { return { blob: blob }; });
            })
            .then(function (res) {
                if (session !== remoteStreamSession) return;
                remoteStreamPendingShot = false;
                updateStreamControlLabels();
                if (!remoteStreamOpen) return;
                if (res.expired) {
                    closeRemoteStream();
                    remoteExpired();
                    return;
                }
                if (!res.blob || !res.blob.size) {
                    enterStreamReview("error", null, "", t("remote.screenError"));
                    return;
                }
                enterStreamReview("shot", res.blob,
                    "screen-" + remoteStreamMonitor + "-" + streamTimestamp() + ".png");
            })
            .catch(function () {
                if (session !== remoteStreamSession) return;
                remoteStreamPendingShot = false;
                updateStreamControlLabels();
                if (!remoteStreamOpen) return;
                enterStreamReview("error", null, "", t("remote.offline"));
            });
    }

    function revokeStreamPreview() {
        if (!remoteStreamPreviewUrl) return;
        try { URL.revokeObjectURL(remoteStreamPreviewUrl); } catch (e) { /* ignore */ }
        remoteStreamPreviewUrl = "";
    }

    function enterStreamReview(mode, blob, name, errorMessage) {
        if (remoteStreamRecState === "preparing") {
            remoteStreamRecState = "idle";
            updateStreamControlLabels();
        }
        remoteStreamExpectFeed = false;
        stopRemoteStreamFeed();
        stopStreamDrawLoop();
        clearStreamBarTimer();
        remoteStreamReviewMode = mode;
        remoteStreamSending = false;
        remoteStreamCapture = blob ? { blob: blob, name: name, kind: mode } : null;
        revokeStreamPreview();
        if (remStream) remStream.classList.add("review");
        setStreamBarOpen(false);
        if (remReview) remReview.style.display = "";
        if (remReviewShot) { remReviewShot.style.display = "none"; remReviewShot.removeAttribute("src"); }
        if (remReviewVideo) {
            remReviewVideo.style.display = "none";
            try { remReviewVideo.pause(); } catch (e) { /* ignore */ }
            remReviewVideo.removeAttribute("src");
            try { remReviewVideo.load(); } catch (e) { /* ignore */ }
        }
        if (remReviewProgress) remReviewProgress.style.display = "none";
        if (remReviewProgressBar) remReviewProgressBar.style.width = "0%";
        if (btnStreamSend) btnStreamSend.disabled = false;
        if (btnStreamResume) btnStreamResume.disabled = false;
        if (btnStreamReviewClose) btnStreamReviewClose.disabled = false;
        var hasCapture = mode === "shot" || mode === "recording";
        if (mode === "shot" && blob) {
            remoteStreamPreviewUrl = URL.createObjectURL(blob);
            remReviewShot.src = remoteStreamPreviewUrl;
            remReviewShot.alt = t("remote.reviewShotAlt");
            remReviewShot.style.display = "";
            remReviewTitle.textContent = t("remote.shotReviewTitle");
        } else if (mode === "recording" && blob) {
            remoteStreamPreviewUrl = URL.createObjectURL(blob);
            remReviewVideo.src = remoteStreamPreviewUrl;
            remReviewVideo.style.display = "";
            remReviewTitle.textContent = t("remote.recReviewTitle");
        } else {
            remReviewTitle.textContent = t("remote.streamError");
        }
        if (remReviewDests) remReviewDests.style.display = hasCapture ? "" : "none";
        if (btnStreamSend) btnStreamSend.style.display = hasCapture ? "" : "none";
        if (btnStreamResume) {
            btnStreamResume.textContent = t(hasCapture ? "remote.resumeStream" : "remote.retry");
        }
        showStreamReviewStatus(errorMessage || "", !!errorMessage);
        if (remoteInfo) {
            renderRemoteDestinations(remoteInfo.destinations || [],
                Number(remoteInfo.max_destinations) || 10);
        }
    }

    function resumeRemoteStream() {
        if (!remoteStreamOpen || remoteStreamSending) return;
        revokeStreamPreview();
        remoteStreamCapture = null;
        remoteStreamReviewMode = "";
        remoteStreamPendingShot = false;
        if (remReview) remReview.style.display = "none";
        if (remReviewShot) { remReviewShot.style.display = "none"; remReviewShot.removeAttribute("src"); }
        if (remReviewVideo) {
            remReviewVideo.style.display = "none";
            try { remReviewVideo.pause(); } catch (e) { /* ignore */ }
            remReviewVideo.removeAttribute("src");
            try { remReviewVideo.load(); } catch (e) { /* ignore */ }
        }
        if (remReviewProgress) remReviewProgress.style.display = "none";
        showStreamReviewStatus("", false);
        if (remStream) remStream.classList.remove("review");
        updateStreamControlLabels();
        startRemoteStreamFeed();
        setStreamBarOpen(true);
        scheduleStreamBarHide();
    }

    function streamBlobToFile(blob, name) {
        try {
            if (typeof File === "function") {
                return new File([blob], name, { type: blob.type || "application/octet-stream" });
            }
        } catch (e) {
            /* fall through */
        }
        try {
            blob.name = name;
            return blob;
        } catch (e2) {
            return null;
        }
    }

    function sendRemoteStreamCapture() {
        if (!remoteStreamOpen || remoteStreamSending) return;
        if (remoteStreamReviewMode !== "shot" && remoteStreamReviewMode !== "recording") return;
        var capture = remoteStreamCapture;
        if (!capture || !capture.blob) return;
        var destParam = remoteDestParam();
        if (!destParam) {
            showStreamReviewStatus(t("remote.chooseOne"), true);
            return;
        }
        var file = streamBlobToFile(capture.blob, capture.name);
        if (!file) {
            showStreamReviewStatus(t("remote.uploadError"), true);
            return;
        }
        var session = remoteStreamSession;
        remoteStreamSending = true;
        if (btnStreamSend) btnStreamSend.disabled = true;
        if (btnStreamResume) btnStreamResume.disabled = true;
        if (btnStreamReviewClose) btnStreamReviewClose.disabled = true;
        showStreamReviewStatus("", false);
        if (remReviewProgress) remReviewProgress.style.display = "";
        if (remReviewProgressBar) remReviewProgressBar.style.width = "0%";
        uploadRemoteFile(file, destParam, rtoken, function (pct, fileName) {
            if (remReviewProgressBar) remReviewProgressBar.style.width = pct + "%";
            showStreamReviewStatus(t("remote.sending", fileName, String(pct)), false);
        })
            .then(function (resp) {
                if (session !== remoteStreamSession) return;
                remoteStreamSending = false;
                var copies = (resp && resp.destinations && resp.destinations.length) || 1;
                if (!remoteStreamOpen) return;
                closeRemoteStream();
                showRemoteUploadStatus(t("remote.sent", String(copies)), false);
            })
            .catch(function (err) {
                if (session !== remoteStreamSession) return;
                remoteStreamSending = false;
                if (btnStreamReviewClose) btnStreamReviewClose.disabled = false;
                if (!remoteStreamOpen) return;
                if (btnStreamSend) btnStreamSend.disabled = false;
                if (btnStreamResume) btnStreamResume.disabled = false;
                if (remReviewProgress) remReviewProgress.style.display = "none";
                var status = err && err.status;
                if (err && err.expired) {
                    closeRemoteStream();
                    remoteExpired();
                } else if (err && err.network) {
                    showStreamReviewStatus(t("remote.offline"), true);
                } else if (status === 401 || status === 403) {
                    closeRemoteStream();
                    remoteExpired();
                } else {
                    showStreamReviewStatus(remoteUploadErrorText(status, err && err.data), true);
                }
            });
    }

    function openRemoteStream(monitor) {
        if (!rtoken) return;
        if (remoteStreamOpen) closeRemoteStream();
        remoteStreamSession++;
        remoteStreamOpen = true;
        remoteStreamMonitor = monitor;
        remoteStreamReviewMode = "";
        remoteStreamCapture = null;
        remoteStreamSending = false;
        remoteStreamPendingShot = false;
        remoteStreamExpectFeed = true;
        remoteStreamRecState = "idle";
        remoteStreamRecChunks = [];
        remoteStreamRecFailed = false;
        if (remReview) remReview.style.display = "none";
        if (remReviewShot) { remReviewShot.style.display = "none"; remReviewShot.removeAttribute("src"); }
        if (remReviewVideo) {
            remReviewVideo.style.display = "none";
            try { remReviewVideo.pause(); } catch (e) { /* ignore */ }
            remReviewVideo.removeAttribute("src");
            try { remReviewVideo.load(); } catch (e) { /* ignore */ }
        }
        showStreamReviewStatus("", false);
        if (remStream) {
            remStream.style.display = "flex";
            remStream.classList.remove("review");
        }
        if (remStreamRec) remStreamRec.style.display = "none";
        if (document.body) document.body.classList.add("stream-open");
        updateStreamControlLabels();
        startRemoteStreamFeed();
        setStreamBarOpen(true);
        scheduleStreamBarHide();
    }

    function closeRemoteStream() {
        var wasRecording = remoteStreamRecState === "recording" || remoteStreamRecState === "stopping";
        var recorder = remoteStreamRecorder;
        remoteStreamSession++;
        remoteStreamOpen = false;
        remoteStreamReviewMode = "";
        remoteStreamCapture = null;
        remoteStreamSending = false;
        remoteStreamPendingShot = false;
        remoteStreamExpectFeed = false;
        if (recorder) {
            recorder.onstop = null;
            recorder.ondataavailable = null;
            recorder.onerror = null;
            if (wasRecording) {
                try {
                    if (recorder.state !== "inactive") recorder.stop();
                } catch (e) {
                    /* ignore */
                }
            }
        }
        remoteStreamRecChunks = [];
        remoteStreamRecFailed = false;
        releaseStreamRecorder();
        clearStreamBarTimer();
        if (remoteStreamFlashTimer) {
            window.clearTimeout(remoteStreamFlashTimer);
            remoteStreamFlashTimer = 0;
        }
        stopRemoteStreamFeed();
        stopStreamDrawLoop();
        revokeStreamPreview();
        if (remReview) remReview.style.display = "none";
        if (remReviewShot) { remReviewShot.style.display = "none"; remReviewShot.removeAttribute("src"); }
        if (remReviewVideo) {
            remReviewVideo.style.display = "none";
            try { remReviewVideo.pause(); } catch (e) { /* ignore */ }
            remReviewVideo.removeAttribute("src");
            try { remReviewVideo.load(); } catch (e) { /* ignore */ }
        }
        if (remReviewProgress) remReviewProgress.style.display = "none";
        if (remReviewProgressBar) remReviewProgressBar.style.width = "0%";
        showStreamReviewStatus("", false);
        if (remStreamRec) remStreamRec.style.display = "none";
        if (btnStreamSend) btnStreamSend.disabled = false;
        if (btnStreamResume) btnStreamResume.disabled = false;
        if (btnStreamReviewClose) btnStreamReviewClose.disabled = false;
        updateStreamControlLabels();
        setStreamBarOpen(false);
        if (remStream) {
            remStream.style.display = "none";
            remStream.classList.remove("review");
        }
        if (document.body) document.body.classList.remove("stream-open");
        remoteStreamMonitor = 0;
    }

    function onStreamImageError() {
        if (!remoteStreamOpen || remoteStreamReviewMode || !remoteStreamExpectFeed) return;
        // The feed could not start (bad monitor, server unreachable, or
        // the session rotated): offer Retry or Close.
        enterStreamReview("error", null, "", t("remote.streamError"));
    }

    function remoteDisconnect() {
        var token = rtoken;
        closeRemoteStream();
        rtoken = "";
        storeForget(RTOKEN_KEY);
        remoteInfo = null;
        remoteMonitorsSig = "";
        remoteDestSig = "";
        remoteSelected = null;
        stopRemotePolling();
        if (token) {
            fetchWithTimeout("/api/remote/disconnect?rtoken=" + encodeURIComponent(token),
                { method: "POST" }, 8000).catch(function () { /* local state is cleared anyway */ });
        }
        syncRemotePage();
        showRemoteError("");
        showRemoteUploadStatus("", false);
        remProgress.style.display = "none";
        remShotWrap.style.display = "none";
        remShotStatus.style.display = "none";
        remMonitors.innerHTML = "";
        remDestinations.innerHTML = "";
        remFileName.textContent = t("remote.noFile");
    }

    if (navHome) {
        navHome.addEventListener("click", function () { switchPage("home"); });
    }
    if (navRemote) {
        navRemote.addEventListener("click", function () { switchPage("remote"); });
    }
    if (remCodeInput) {
        remCodeInput.addEventListener("input", function () {
            var raw = normalizeRemoteCode(remCodeInput.value);
            var shown = raw.length > 4 ? raw.slice(0, 4) + "-" + raw.slice(4) : raw;
            if (remCodeInput.value !== shown) remCodeInput.value = shown;
        });
        remCodeInput.addEventListener("keydown", function (e) {
            if (e.key === "Enter") remoteUnlock();
        });
    }
    if (btnRemoteUnlock) btnRemoteUnlock.addEventListener("click", remoteUnlock);
    if (remFileInput) remFileInput.addEventListener("change", refreshRemoteFileLabel);
    if (btnRemoteUpload) btnRemoteUpload.addEventListener("click", startRemoteUpload);
    if (btnRemoteDisconnect) btnRemoteDisconnect.addEventListener("click", remoteDisconnect);

    // Live-screen overlay controls: edge arrow pulls out the side bar,
    // which hides itself again a few seconds after the last tap.
    if (remStreamArrow) remStreamArrow.addEventListener("click", toggleStreamBar);
    if (remStreamBar) {
        remStreamBar.addEventListener("click", function () {
            if (remoteStreamBarOpen) scheduleStreamBarHide();
        });
    }
    if (remStreamImg) remStreamImg.addEventListener("error", onStreamImageError);
    if (btnStreamShot) btnStreamShot.addEventListener("click", captureRemoteStreamShot);
    if (btnStreamRec) btnStreamRec.addEventListener("click", toggleRemoteRecording);
    if (btnStreamClose) btnStreamClose.addEventListener("click", closeRemoteStream);
    if (btnStreamSend) btnStreamSend.addEventListener("click", sendRemoteStreamCapture);
    if (btnStreamResume) btnStreamResume.addEventListener("click", resumeRemoteStream);
    if (btnStreamReviewClose) btnStreamReviewClose.addEventListener("click", closeRemoteStream);

    // The overlay wiring runs above the no-token gate below: the #pair=
    // QR link opens this overlay on a locked page, Pair button included.
    if (!token) {
        showSessionScreen("");
        return;
    }

    function formatSize(bytes) {
        var units = LANG === "fr" ? ["o", "Ko", "Mo", "Go"] : ["B", "KB", "MB", "GB"];
        if (bytes < 1024) return bytes + " " + units[0];
        if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " " + units[1];
        if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + " " + units[2];
        return (bytes / (1024 * 1024 * 1024)).toFixed(2) + " " + units[3];
    }

    function formatSpeed(bytesPerSec) {
        if (!bytesPerSec) return "";
        return formatSize(bytesPerSec) + "/s";
    }

    function formatEta(seconds) {
        if (!seconds && seconds !== 0) return "";
        if (seconds < 60) return seconds + "s";
        var m = Math.floor(seconds / 60);
        var s = seconds % 60;
        return m + "min " + s + "s";
    }

    // --- EFFECTS ----------------------------------------------------
    // Pointer-driven bits of the motion layer (the spring tab
    // indicator). Everything else lives in the CSS. Nothing here runs
    // when the OS asks for reduced motion.
    var reducedMotion = !!(window.matchMedia &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches);

    // --- Spring-driven indicator under the active tab.
    var tabIndicator = document.getElementById("tab-indicator");
    var tabsWrap = document.getElementById("tabs");
    var indicator = { x: 0, w: 0, vx: 0, vw: 0, tx: 0, tw: 0, running: false };

    function indicatorTarget() {
        var active = document.querySelector(".tab.active");
        if (!active || !tabsWrap) return;
        // Offset by the wrapper border: the indicator lives inside the
        // padding box, the tabs are laid out from it too.
        var border = tabsWrap.clientLeft;
        indicator.tx = active.offsetLeft - border;
        indicator.tw = active.offsetWidth;
    }

    function indicatorPaint() {
        tabIndicator.style.width = indicator.w + "px";
        tabIndicator.style.transform = "translateX(" + indicator.x + "px)";
    }

    function indicatorTick() {
        var stiff = 210;
        var damp = 17;
        var dt = 1 / 60;

        indicator.vx += (indicator.tx - indicator.x) * stiff * dt;
        indicator.vx -= indicator.vx * damp * dt;
        indicator.x += indicator.vx * dt;

        indicator.vw += (indicator.tw - indicator.w) * stiff * dt;
        indicator.vw -= indicator.vw * damp * dt;
        indicator.w += indicator.vw * dt;

        var done = Math.abs(indicator.tx - indicator.x) < 0.2 &&
            Math.abs(indicator.vx) < 0.4 &&
            Math.abs(indicator.tw - indicator.w) < 0.2 &&
            Math.abs(indicator.vw) < 0.4;
        if (done) {
            indicator.x = indicator.tx;
            indicator.w = indicator.tw;
            indicator.vx = indicator.vw = 0;
            indicatorPaint();
            indicator.running = false;
            return;
        }
        indicatorPaint();
        requestAnimationFrame(indicatorTick);
    }

    function moveTabIndicator(animate) {
        if (!tabIndicator) return;
        var prevTx = indicator.tx;
        var prevTw = indicator.tw;
        indicatorTarget();
        if (!animate || reducedMotion) {
            indicator.x = indicator.tx;
            indicator.w = indicator.tw;
            indicator.vx = indicator.vw = 0;
            indicatorPaint();
            return;
        }
        // Coming back to where we already are: nothing to spring.
        if (prevTx === indicator.tx && prevTw === indicator.tw) return;
        if (!indicator.running) {
            indicator.running = true;
            requestAnimationFrame(indicatorTick);
        }
    }

    if (tabIndicator) {
        moveTabIndicator(false);
        window.addEventListener("resize", function () {
            moveTabIndicator(false);
        });
        // Fonts and the theme switch can change widths after load.
        window.addEventListener("load", function () {
            moveTabIndicator(false);
        });
    }

    // --- TABS ---
    var tabs = document.querySelectorAll(".tab");
    var tabSend = document.getElementById("tab-send");
    var tabReceive = document.getElementById("tab-receive");

    tabs.forEach(function (tab) {
        tab.addEventListener("click", function () {
            tabs.forEach(function (t2) { t2.classList.remove("active"); });
            tab.classList.add("active");
            moveTabIndicator(true);
            if (tab.dataset.tab === "send") {
                tabSend.style.display = "";
                tabReceive.style.display = "none";
            } else {
                tabSend.style.display = "none";
                tabReceive.style.display = "";
                loadFiles();
            }
            refreshQuota();
        });
    });

    // --- QUOTA ---
    var quotaBar = document.getElementById("quota-bar");
    var quotaText = document.getElementById("quota-text");
    var quotaTrack = document.getElementById("quota-track");
    var quotaFill = document.getElementById("quota-fill");

    function formatQuota(bytes) {
        var fr = LANG === "fr";
        var value, unit;
        if (bytes >= 1024 * 1024 * 1024) {
            value = (bytes / (1024 * 1024 * 1024)).toFixed(3);
            unit = fr ? " Go" : " GB";
        } else if (bytes >= 1024 * 1024) {
            value = (bytes / (1024 * 1024)).toFixed(1);
            unit = fr ? " Mo" : " MB";
        } else if (bytes >= 1024) {
            value = (bytes / 1024).toFixed(1);
            unit = fr ? " Ko" : " KB";
        } else {
            return bytes + (fr ? " o" : " B");
        }
        return parseFloat(value).toString().replace(".", fr ? "," : ".") + unit;
    }

    // Perf: every value is diffed before it is written - the old code
    // replaced the text node and rewrote className on every 5 s tick
    // even when nothing had changed (a pointless style invalidation
    // every 5 seconds). The resulting DOM state is identical, class
    // for class; the "offline" class from a failed poll is still
    // wiped by the next successful render (it never matches).
    function renderQuota(usage, limit) {
        if (quotaBar.style.display !== "block") quotaBar.style.display = "block";
        var cls = "quota-text";
        var txt;
        if (limit > 0) {
            txt = formatQuota(usage) + " / " + formatQuota(limit);
            cls += usage >= limit ? " full" : " ok";
        } else {
            txt = t("quota.unlimited", formatQuota(usage));
        }
        if (quotaText.textContent !== txt) quotaText.textContent = txt;
        if (quotaText.className !== cls) quotaText.className = cls;
        if (quotaTrack.style.display !== "") quotaTrack.style.display = "";
        if (limit > 0) {
            // The fill eases to its new value (see .quota-fill in the
            // CSS); a first paint at 0 keeps it from jumping.
            quotaFill.classList.remove("indeterminate");
            quotaFill.classList.toggle("full", usage >= limit);
            var w = Math.min(100, (usage / limit) * 100).toFixed(1) + "%";
            if (quotaFill.style.width !== w) quotaFill.style.width = w;
        } else {
            // No percentage to show: the fill sweeps instead, so the
            // panel never looks unfinished.
            if (quotaFill.style.width !== "") quotaFill.style.width = "";
            quotaFill.classList.add("indeterminate");
            quotaFill.classList.remove("full");
        }
    }

    // Polling: one request in flight at a time, a deadline, and a visible
    // verdict. Silence is what made a stalled server look like a frozen,
    // black page.
    var quotaBusy = false;
    var quotaFailures = 0;

    // Runs on every quota tick (no new poll of its own).
    function handlePairing(pairing, associated) {
        if (pairFromLink) {
            // Pinned by the #pair= link: the desktop asked for this
            // overlay explicitly, so neither an expired window nor the
            // "already registered" shortcut may close it behind the
            // user's back. The unpin happens in closePairScreen.
            return;
        }
        if (!pairing) {
            // Window expired: hide everything (manual open or not -
            // expiry wins), arm the next window.
            setPairDismissed(false);
            pairManuallyOpened = false;
            pairScreen.style.display = "none";
            pairBanner.style.display = "none";
            return;
        }
        if (associated) {
            // Already registered: pairing is not this page's business.
            // (Defensive hide - a successful pair reloads the page.)
            pairScreen.style.display = "none";
            pairBanner.style.display = "none";
            return;
        }
        if (currentXhr !== null || sendQueue.length > 0) {
            // Busy guard: a transfer runs - never cover its progress.
            // An overlay AUTO-pushed before the upload started steps
            // down; one the user opened from the banner stays up (the
            // banner is the door in while busy, not a ≤5 s glimpse).
            if (!pairManuallyOpened) pairScreen.style.display = "none";
            pairBanner.style.display = "";
            return;
        }
        pairBanner.style.display = "none";
        if (!pairDismissed() && pairScreen.style.display === "none") {
            openPairScreen();   // once per window: a close sets dismissed
        }
    }

    function refreshQuota() {
        if (appEl.style.display === "none") return;
        if (quotaBusy) return;
        quotaBusy = true;

        fetchWithTimeout("/api/quota?" + authQuery(), null, 8000)
            .then(function (r) {
                if (r.status === 401 || r.status === 403) {
                    endSession(t("session.expired"));
                    return null;
                }
                if (!r.ok) throw new Error("http " + r.status);
                return r.json();
            })
            .then(function (data) {
                if (!data || typeof data.usage_bytes !== "number") return;
                quotaFailures = 0;
                renderQuota(data.usage_bytes, data.limit_bytes || 0);
                if (data.device) storeWrite(DEVICE_KEY, data.device);
                handlePairing(!!data.pairing, !!data.device);
            })
            .catch(function () {
                quotaFailures++;
                if (quotaFailures >= 3) {
                    quotaBar.style.display = "block";
                    quotaText.className = "quota-text offline";
                    quotaText.textContent = t("quota.offline");
                    quotaTrack.style.display = "none";
                }
            })
            .finally(function () {
                quotaBusy = false;
            });
    }

    refreshQuota();
    // Perf: no quota fetch while the tab is hidden (iOS suspends the
    // page anyway - the tick would only cost a wake-up); coming back
    // to the tab refreshes immediately instead of waiting out the
    // interval. The 5 s cadence while visible is unchanged, so the
    // pairing window still ticks exactly every 5 seconds.
    setInterval(function () {
        if (!document.hidden) refreshQuota();
    }, 5000);
    document.addEventListener("visibilitychange", function () {
        if (!document.hidden) refreshQuota();
    });

    // --- UPLOAD ---
    var dropZone = document.getElementById("drop-zone");
    var fileInput = document.getElementById("file-input");
    var folderInput = document.getElementById("folder-input");
    var btnChooseFiles = document.getElementById("btn-choose-files");
    var transferInfo = document.getElementById("transfer-info");
    var successMsg = document.getElementById("success-msg");
    var errorMsg = document.getElementById("error-msg");

    var filenameEl = document.getElementById("filename");
    var filesizeEl = document.getElementById("filesize");
    var queueCount = document.getElementById("queue-count");
    var progressBar = document.getElementById("progress-bar");
    var progressText = document.getElementById("progress-text");
    var btnCancel = document.getElementById("btn-cancel");
    var btnNew = document.getElementById("btn-new");
    var btnRetry = document.getElementById("btn-retry");
    var successFilename = document.getElementById("success-filename");
    var successSize = document.getElementById("success-size");
    var successHash = document.getElementById("success-hash");
    var errorDetail = document.getElementById("error-detail");

    // Options panel: one pre-flight screen per batch that needs zipping.
    var sendOptions = document.getElementById("send-options");
    var sendOptionsList = document.getElementById("send-options-list");
    var chkZipPassword = document.getElementById("chk-zip-password");
    var zipPasswordInput = document.getElementById("zip-password-input");
    var zipMode = document.getElementById("zip-mode");
    var btnStart = document.getElementById("btn-start");
    var progressWrap = document.getElementById("progress-wrap");

    var currentXhr = null;
    var currentZip = null;     // AbortController of the zip run in flight
    var pendingBatch = null;   // batch waiting behind the options panel
    var pendingEpoch = 0;      // epoch the pending batch was prepared at

    // --- Send queue: many files (and zipped folders) travel one after
    // the other; the badge counts them (2 / 5) while they run, and the
    // success screen sums the batch up when the last one lands.
    var sendQueue = [];
    var queueTotal = 0;
    var queueBytes = 0;
    var queueDone = 0;
    var prepareEpoch = 0;   // bumped on cancel: a pending zip must not
                            // start uploads after the user gave up

    function updateQueueBadge() {
        if (queueTotal > 1) {
            queueCount.textContent = (queueDone + 1) + " / " + queueTotal;
            queueCount.style.display = "";
        } else {
            queueCount.style.display = "none";
        }
    }

    function finishQueue() {
        sendQueue = [];
        queueTotal = 0;
        queueCount.style.display = "none";
        refreshQuota();
    }

    function enqueueFiles(files) {
        if (!files || !files.length) {
            showSendView("drop");
            return;
        }
        sendQueue = files.slice();
        queueTotal = files.length;
        queueBytes = 0;
        files.forEach(function (f) { queueBytes += f.size || 0; });
        queueDone = 0;
        updateQueueBadge();
        pumpQueue();
    }

    function pumpQueue() {
        if (!sendQueue.length) {
            finishQueue();
            return;
        }
        updateQueueBadge();
        uploadFile(sendQueue.shift());
    }

    function showSendView(view) {
        transferInfo.style.display = "none";
        successMsg.style.display = "none";
        errorMsg.style.display = "none";

        if (view === "drop") {
            dropZone.style.display = "";
        } else if (view === "transfer") {
            dropZone.style.display = "none";
            // The panel is a pre-flight screen: only showOptionsPanel
            // brings it back up; every upload view starts without it,
            // with the progress elements back to their default state.
            sendOptions.style.display = "none";
            progressWrap.style.display = "";
            progressText.style.display = "";
            transferInfo.style.display = "";
        } else if (view === "success") {
            dropZone.style.display = "none";
            successMsg.style.display = "";
        } else if (view === "error") {
            dropZone.style.display = "none";
            errorMsg.style.display = "";
        }
    }

    // One send travels as a sequence of small multipart slices (128 MiB):
    // a giant composed Blob in a single request is what Gecko refuses to
    // drain (the user's Zen shows 100% and the server never sees the end
    // of the body), while small requests are proven to work everywhere.
    // The server appends the slices in order into a staging file and
    // answers with the byte count it has committed; that count is the
    // only thing that advances our offset, which is what makes a retry
    // after a lost response safe (the server truncates any stale tail
    // back to our offset before appending).
    var SLICE_SIZE = 128 * 1024 * 1024;

    function makeUploadId() {
        var bytes = new Uint8Array(8);
        if (window.crypto && window.crypto.getRandomValues) {
            window.crypto.getRandomValues(bytes);
        } else {
            for (var i = 0; i < 8; i++) bytes[i] = Math.floor(Math.random() * 256);
        }
        var id = "";
        for (var j = 0; j < 8; j++) id += ("0" + bytes[j].toString(16)).slice(-2);
        return id;
    }

    // The send currently in flight ({id, name}) so cancel and terminal
    // failures can tell the server to drop the staging file it may have
    // left behind.
    var currentSend = null;

    function sendCleanup() {
        // Disarm FIRST, before the early return: a cancel with nothing
        // to tell the server (zip or pre-flight) must still restore the
        // title and silence beforeunload. Every cleanup path funnels
        // through here - the terminal failure above, btnCancel below -
        // and the success/session paths disarm at their own
        // currentSend = null, so no exit can leave the guard armed.
        setTransferActive(false);
        if (!currentSend) return;
        var url = "/api/upload?" + authQuery() +
            "&cancel=1&upload=" + currentSend.id +
            "&name=" + encodeURIComponent(currentSend.name);
        currentSend = null;
        // Best-effort: the page stays open, a plain fetch is enough.
        fetch(url, { method: "POST", keepalive: true }).catch(function () {});
    }

    // --- Perf: the transfer readout paints only what moved. XHR
    // upload progress and zip onProgress fire far more often than the
    // screen can show: every event used to rewrite the bar width (a
    // layout invalidation), the tab title (a document-level
    // mutation) and the text node. Width and title now move only
    // with the integer percentage; the text - its speed/ETA suffix
    // changes on every call - is throttled to 4 Hz, except when the
    // percentage itself moved, so milestones stay instant. Every
    // transfer start calls resetTransferPaint() to arm the diff.
    var progLastPct = -1;
    var progLastTxt = null;
    var progLastTxtAt = 0;

    function resetTransferPaint() {
        progLastPct = -1;
        progLastTxt = null;
        progLastTxtAt = 0;
    }

    function paintTransfer(pct, txt) {
        var pctChanged = pct !== progLastPct;
        if (pctChanged) {
            progLastPct = pct;
            progressBar.style.width = pct + "%";
            if (transferActive) setTransferActive(true, pct);
        }
        if (txt === progLastTxt) return;
        var now = performance.now();
        if (!pctChanged && now - progLastTxtAt < 250) return;
        progLastTxt = txt;
        progLastTxtAt = now;
        progressText.textContent = txt;
    }

    function uploadFile(file) {
        filenameEl.textContent = file.name;
        filesizeEl.textContent = formatSize(file.size);
        resetTransferPaint();
        progressBar.style.width = "0%";
        progressText.textContent = "0%";
        showSendView("transfer");

        var uploadId = makeUploadId();
        setTransferActive(true);   // the send starts now: 0% in the title
        var committed = 0;   // bytes the server has confirmed
        var attempts = 0;    // retries of the current slice
        var resyncs = 0;     // consecutive 409s that made no progress
        var uploadStart = performance.now();
        currentSend = { id: uploadId, name: file.name };

        function failTerminal(msg) {
            sendCleanup();
            currentXhr = null;
            sendQueue = [];
            finishQueue();
            errorDetail.textContent = msg;
            showSendView("error");
        }

        function sendSlice() {
            // A cancelled or superseded send must not resume from a
            // retry still waiting on its timer.
            if (!currentSend || currentSend.id !== uploadId) return;

            var end = Math.min(committed + SLICE_SIZE, file.size);
            var isLast = end === file.size ? 1 : 0;
            var slice = file.slice(committed, end);

            var formData = new FormData();
            // The explicit name matters: Blob.slice drops the name, and
            // the server keys the staging file off it.
            formData.append("file", slice, file.name);

            var xhr = new XMLHttpRequest();
            currentXhr = xhr;

            xhr.upload.addEventListener("progress", function (e) {
                if (!e.lengthComputable) return;
                var overall = committed + e.loaded;
                // A 0-byte file has no denominator (0/0 is NaN): it goes
                // out as a single empty slice, so report it as complete.
                var pct = file.size > 0
                    ? Math.min(100, Math.round((overall / file.size) * 100))
                    : 100;
                var txt = pct + "%";
                var elapsed = (performance.now() - uploadStart) / 1000;
                var speed = formatSpeed(overall / elapsed);
                var remaining = file.size > 0
                    ? (file.size - overall) / (overall / elapsed) : 0;
                if (speed) txt += " - " + speed;
                if (remaining > 0 && remaining < 86400) txt += " - " + formatEta(Math.round(remaining));
                // The last slice's answer carries a whole-file hash read
                // back from disk; say so while that is computed.
                if (pct === 100 && isLast) txt = t("upload.finalizing");
                paintTransfer(pct, txt);
            });

            xhr.addEventListener("load", function () {
                currentXhr = null;
                if (!currentSend || currentSend.id !== uploadId) return; // cancelled
                if (xhr.status === 401 || xhr.status === 403) {
                    sendQueue = [];
                    currentSend = null;
                    setTransferActive(false);   // session gone: title back
                    endSession(t("session.expired"));
                    return;
                }

                var resp = null;
                try { resp = JSON.parse(xhr.responseText); } catch (err) { resp = null; }

                if (xhr.status === 409) {
                    // Resync, not a failure: the server reports how much
                    // of the staging file survived; continue from there.
                    resyncs++;
                    if (resyncs >= 3) {
                        failTerminal(t("upload.serverError", 409));
                        return;
                    }
                    committed = (resp && resp.size) || 0;
                    sendSlice();
                    return;
                }

                if (xhr.status === 200 && resp && resp.success) {
                    attempts = 0;
                    resyncs = 0;
                    if (isLast) {
                        currentSend = null;
                        // Landed: title back to base. The next queued
                        // upload re-arms inside pumpQueue -> uploadFile,
                        // so a batch keeps its guard continuously.
                        setTransferActive(false);
                        queueDone++;
                        if (sendQueue.length) {
                            pumpQueue();    // next file, badge follows along
                            return;
                        }
                        showBatchSuccess(resp);
                        finishQueue();
                        return;
                    }
                    // The committed count comes only from the server: a
                    // success that omits it is a protocol violation, and
                    // guessing forward with our own arithmetic would
                    // desync the staging file.
                    if (typeof resp.size !== "number") {
                        failTerminal(t("upload.serverError", xhr.status));
                        return;
                    }
                    committed = resp.size;
                    sendSlice();
                    return;
                }

                // An honest stall (400), a hiccup (408/5xx) or the part
                // limiter (429) are recoverable: same slice, same offset.
                var retryable = xhr.status === 400 || xhr.status === 408 ||
                    xhr.status === 429 || xhr.status >= 500;
                if (retryable && attempts < 3) {
                    attempts++;
                    setTimeout(sendSlice, xhr.status === 429 ? 3000 : 1000);
                    return;
                }
                failTerminal((resp && resp.error) || t("upload.serverError", xhr.status));
            });

            xhr.addEventListener("error", function () {
                currentXhr = null;
                if (!currentSend || currentSend.id !== uploadId) return; // cancelled
                if (attempts < 3) {
                    attempts++;
                    setTimeout(sendSlice, 1000);
                    return;
                }
                failTerminal(t("upload.unreachable"));
            });

            xhr.open("POST", "/api/upload?" + authQuery() +
                "&upload=" + uploadId +
                "&name=" + encodeURIComponent(file.name) +
                "&offset=" + committed +
                "&total=" + file.size +
                "&last=" + isLast);
            xhr.send(formData);
        }

        sendSlice();
    }

    // One file keeps its detailed screen; a batch reports the count and
    // the total instead of only the last file's numbers.
    function showBatchSuccess(resp) {
        if (queueTotal > 1) {
            successFilename.textContent = t("success.multiple", queueTotal);
            successSize.textContent = formatSize(queueBytes);
            successHash.style.display = "none";
        } else {
            successFilename.textContent = resp.filename;
            successSize.textContent = formatSize(resp.size);
            if (resp.sha256) {
                successHash.textContent = "SHA-256: " + resp.sha256;
                successHash.style.display = "";
            } else {
                successHash.style.display = "none";
            }
        }
        showSendView("success");
    }

    // --- Folder support: a dropped or picked folder travels as one
    // .zip built here, in the browser - the PC's share folder only ever
    // receives a plain .zip. Entry walking is async and batched:
    // readEntries hands out chunks, so it loops until a chunk comes
    // back empty. Preparing only WALKS metadata and builds a batch
    // descriptor; nothing is zipped until the user starts.
    // batch = { items: [{kind:"file", file} | {kind:"folder", name,
    // entries: [{name, file}], rawSize}], totalRaw }; items keep the
    // original drop order end to end.
    function readAllEntries(reader) {
        return new Promise(function (resolve, reject) {
            var all = [];
            (function loop() {
                reader.readEntries(function (batch) {
                    if (!batch.length) { resolve(all); return; }
                    all = all.concat(Array.prototype.slice.call(batch));
                    loop();
                }, reject);
            })();
        });
    }

    function collectFolderFiles(entry, prefix) {
        if (entry.isFile) {
            return new Promise(function (resolve, reject) {
                entry.file(function (f) {
                    resolve([{ name: prefix + entry.name, file: f }]);
                }, reject);
            });
        }
        if (!entry.isDirectory) return Promise.resolve([]);
        return readAllEntries(entry.createReader()).then(function (children) {
            var chain = Promise.resolve([]);
            children.forEach(function (child) {
                chain = chain.then(function (acc) {
                    return collectFolderFiles(child, prefix + entry.name + "/")
                        .then(function (more) { return acc.concat(more); });
                });
            });
            return chain;
        });
    }

    function addFolderItem(batch, name, entries) {
        var rawSize = 0;
        entries.forEach(function (e) { rawSize += (e.file && e.file.size) || 0; });
        batch.items.push({ kind: "folder", name: name, entries: entries, rawSize: rawSize });
        batch.totalRaw += rawSize;
    }

    function prepareDropped(dataTransfer) {
        var items = dataTransfer && dataTransfer.items ?
            Array.prototype.slice.call(dataTransfer.items) : [];
        var entries = [];
        for (var i = 0; i < items.length; i++) {
            if (items[i].kind !== "file") continue;
            var entry = items[i].webkitGetAsEntry ? items[i].webkitGetAsEntry() : null;
            if (entry) entries.push(entry);
        }
        var batch = { items: [], totalRaw: 0 };
        if (!entries.length) {
            // No entry API, or a plain file drop: the files go as they are.
            var plain = dataTransfer && dataTransfer.files ?
                Array.prototype.slice.call(dataTransfer.files) : [];
            plain.forEach(function (f) {
                batch.items.push({ kind: "file", file: f });
                batch.totalRaw += f.size || 0;
            });
            return Promise.resolve(batch);
        }
        var chain = Promise.resolve(batch);
        entries.forEach(function (entry) {
            chain = chain.then(function (b) {
                if (entry.isFile) {
                    return new Promise(function (resolve, reject) {
                        entry.file(function (f) {
                            b.items.push({ kind: "file", file: f });
                            b.totalRaw += f.size || 0;
                            resolve(b);
                        }, reject);
                    });
                }
                return collectFolderFiles(entry, "").then(function (found) {
                    // An empty folder still travels nowhere (as before).
                    if (found.length) addFolderItem(b, entry.name, found);
                    return b;
                });
            });
        });
        return chain;
    }

    function preparePickedFolders(fileListIn) {
        // <input webkitdirectory>: every file carries webkitRelativePath,
        // grouped per top-level folder and zipped as one on Start.
        var files = Array.prototype.slice.call(fileListIn || []);
        var groups = {};
        var order = [];
        files.forEach(function (f) {
            var rel = f.webkitRelativePath || f.name;
            var slash = rel.indexOf("/");
            var top = slash >= 0 ? rel.slice(0, slash) : f.name;
            if (!groups[top]) { groups[top] = []; order.push(top); }
            groups[top].push({ name: slash >= 0 ? rel.slice(slash + 1) : f.name, file: f });
        });
        var batch = { items: [], totalRaw: 0 };
        order.forEach(function (top) { addFolderItem(batch, top, groups[top]); });
        return Promise.resolve(batch);
    }

    function startPreparing(label) {
        showSendView("transfer");
        filenameEl.textContent = label;
        filesizeEl.textContent = "";
        resetTransferPaint();
        progressBar.style.width = "0%";
        progressText.textContent = t("send.preparing");
    }

    // --- Batch pre-flight: quota check first (fail-open: a flaky
    // usage fetch must never block a send - the server enforces the
    // exact quota at reservation anyway), then ONE options panel for
    // the whole batch when at least one folder needs zipping. A
    // folderless batch travels exactly as before: straight into the
    // upload queue, no panel, no pre-check.

    // Same endpoint and payload shape as the header gauge.
    function fetchQuotaNow() {
        return fetchWithTimeout("/api/quota?" + authQuery(), null, 8000)
            .then(function (r) {
                if (!r.ok) throw new Error("http " + r.status);
                return r.json();
            })
            .then(function (data) {
                if (!data || typeof data.usage_bytes !== "number") {
                    throw new Error("bad quota payload");
                }
                return { usage: data.usage_bytes, limit: data.limit_bytes || 0 };
            });
    }

    // limit 0 = unlimited; a batch exactly filling the remaining space
    // passes (the server refuses only past the line).
    function quotaAllows(totalRaw, usage, limit) {
        if (!limit) return true;
        return totalRaw <= limit - usage;
    }

    // One refusal covers the whole batch: nothing zipped, nothing sent.
    function refuseBatch(totalRaw, quota) {
        var remaining = Math.max(0, quota.limit - quota.usage);
        finishQueue();
        errorDetail.textContent = t("send.tooBig",
            formatSize(totalRaw), formatSize(remaining), formatSize(totalRaw - remaining));
        showSendView("error");
    }

    function prepareThenSend(promise, label) {
        var epoch = ++prepareEpoch;
        startPreparing(label);
        promise.then(function (batch) {
            if (epoch !== prepareEpoch) return;    // cancelled meanwhile
            var hasFolder = false;
            batch.items.forEach(function (it) { if (it.kind === "folder") hasFolder = true; });
            if (!hasFolder) {
                enqueueFiles(batch.items.map(function (it) { return it.file; }));
                return;
            }
            fetchQuotaNow().then(function (quota) {
                if (epoch !== prepareEpoch) return;
                if (!quotaAllows(batch.totalRaw, quota.usage, quota.limit)) {
                    refuseBatch(batch.totalRaw, quota);
                    return;
                }
                showOptionsPanel(batch, epoch);
            }).catch(function (err) {
                // Fail open: log and show the panel anyway.
                console.warn("quota pre-check failed, proceeding", err);
                if (epoch === prepareEpoch) showOptionsPanel(batch, epoch);
            });
        }).catch(function () {
            if (epoch !== prepareEpoch) return;
            finishQueue();
            errorDetail.textContent = t("send.preparingError");
            showSendView("error");
        });
    }

    // The panel lists what the batch carries: loose files by name,
    // folders with name + raw size (metadata only - nothing read yet).
    function renderOptionsList(batch) {
        sendOptionsList.textContent = "";
        batch.items.forEach(function (it) {
            var li = document.createElement("li");
            var name = document.createElement("span");
            name.textContent = it.kind === "folder" ? "\ud83d\udcc1 " + it.name : it.name;
            li.appendChild(name);
            if (it.kind === "folder") {
                var size = document.createElement("span");
                size.className = "send-options-size";
                size.textContent = formatSize(it.rawSize);
                li.appendChild(size);
            }
            sendOptionsList.appendChild(li);
        });
    }

    function updateStartButton() {
        // Box checked with an empty password keeps Start disabled: a
        // forgotten password would mean a lost zip.
        btnStart.disabled = !!(chkZipPassword.checked && !zipPasswordInput.value);
    }

    function showOptionsPanel(batch, epoch) {
        pendingBatch = batch;
        pendingEpoch = epoch;
        renderOptionsList(batch);
        chkZipPassword.checked = false;
        zipPasswordInput.value = "";
        zipPasswordInput.style.display = "none";
        zipMode.value = "deflate";
        updateStartButton();
        showSendView("transfer");   // hides the panel...
        progressWrap.style.display = "none";   // ...and the bar: no work yet
        progressText.style.display = "none";
        sendOptions.style.display = "";
    }

    if (chkZipPassword) {
        chkZipPassword.addEventListener("change", function () {
            zipPasswordInput.style.display = chkZipPassword.checked ? "" : "none";
            updateStartButton();
            if (chkZipPassword.checked) zipPasswordInput.focus();
        });
    }

    if (zipPasswordInput) {
        zipPasswordInput.addEventListener("input", updateStartButton);
    }

    // Commencer: build the folder zips one after the other under one
    // shared AbortController; the bar counts RAW bytes consumed over
    // the folders' raw totals (same denominator in both modes). Each
    // finished zip takes its folder's place in the batch, so the queue
    // uploads the batch in its original drop order.
    function startZipping() {
        var batch = pendingBatch;
        var epoch = pendingEpoch;
        if (!batch || epoch !== prepareEpoch) return;
        var password = chkZipPassword.checked ? zipPasswordInput.value : "";
        var mode = zipMode.value === "store" ? "store" : "deflate";
        pendingBatch = null;

        var folderIdx = [];
        var totalZipRaw = 0;
        batch.items.forEach(function (it, i) {
            if (it.kind === "folder") { folderIdx.push(i); totalZipRaw += it.rawSize; }
        });

        var controller = typeof AbortController !== "undefined" ?
            new AbortController() : null;
        currentZip = controller;

        showSendView("transfer");   // hides the panel
        filesizeEl.textContent = formatSize(batch.totalRaw);
        progressWrap.style.display = "";
        progressText.style.display = "";
        resetTransferPaint();
        progressBar.style.width = "0%";
        progressText.textContent = t("send.zipping", "0%",
            formatSize(0), formatSize(totalZipRaw));
        setTransferActive(true);   // the zip flight starts: 0% in the title

        var doneBefore = 0;
        var chain = Promise.resolve();
        folderIdx.forEach(function (idx) {
            chain = chain.then(function () {
                var item = batch.items[idx];
                var base = doneBefore;
                return OpenDropZip.buildZip(item.entries, {
                    mode: mode,
                    password: password || undefined,
                    signal: controller ? controller.signal : undefined,
                    onProgress: function (doneRaw) {
                        if (epoch !== prepareEpoch) return;
                        var done = Math.min(base + doneRaw, totalZipRaw);
                        var pct = totalZipRaw ? Math.round((done / totalZipRaw) * 100) : 100;
                        paintTransfer(pct, t("send.zipping",
                            pct + "%", formatSize(done), formatSize(totalZipRaw)));
                    }
                }).then(function (blob) {
                    doneBefore = base + item.rawSize;
                    batch.items[idx] = { kind: "file", file:
                        new File([blob], item.name + ".zip", { type: "application/zip" }) };
                });
            });
        });
        chain.then(function () {
            if (epoch !== prepareEpoch) return;
            currentZip = null;
            // Zipping finished: the uploads that follow re-arm one by
            // one (a cancelled batch already disarmed in btnCancel).
            setTransferActive(false);
            enqueueFiles(batch.items.map(function (it) { return it.file; }));
        }).catch(function (err) {
            // Epoch before disarm, mirroring chain.then: a stale
            // catch must not clear a newer transfer's guard.
            if (epoch !== prepareEpoch) return;
            currentZip = null;
            // Abort, cancel or build failure: whatever the reason, the
            // guard must not outlive the zip it was raised for.
            setTransferActive(false);
            if (err && err.cancelled) return;   // btnCancel already reset the view
            finishQueue();
            errorDetail.textContent = t("send.zipFailed");
            showSendView("error");
        });
    }

    if (btnStart) {
        btnStart.addEventListener("click", startZipping);
    }

    dropZone.addEventListener("click", function () {
        fileInput.click();
    });

    if (btnChooseFiles) {
        btnChooseFiles.addEventListener("click", function (e) {
            // The drop zone would open the file picker too.
            e.stopPropagation();
            fileInput.click();
        });
    }

    fileInput.addEventListener("change", function () {
        if (fileInput.files.length > 0) {
            enqueueFiles(Array.prototype.slice.call(fileInput.files));
        }
        fileInput.value = "";
    });

    if (folderInput) {
        folderInput.addEventListener("change", function () {
            if (folderInput.files.length > 0) {
                var rel = folderInput.files[0].webkitRelativePath || "";
                // webkitRelativePath is set for every folder pick; the
                // "..." fallback mirrors the drop handler's label.
                prepareThenSend(preparePickedFolders(folderInput.files),
                    rel ? rel.split("/")[0] : "...");
            }
            folderInput.value = "";
        });
    }

    dropZone.addEventListener("dragover", function (e) {
        e.preventDefault();
        dropZone.classList.add("dragover");
    });

    dropZone.addEventListener("dragleave", function () {
        dropZone.classList.remove("dragover");
    });

    dropZone.addEventListener("drop", function (e) {
        e.preventDefault();
        dropZone.classList.remove("dragover");
        var dt = e.dataTransfer;
        var label = (dt && dt.files && dt.files.length) ? dt.files[0].name : "...";
        prepareThenSend(prepareDropped(dt), label);
    });

    btnCancel.addEventListener("click", function () {
        prepareEpoch++;     // a zip still being built must not start
        pendingBatch = null;
        if (currentZip) {
            currentZip.abort();     // buildZip rejects with cancelled
            currentZip = null;
        }
        if (currentXhr) {
            currentXhr.abort();
            currentXhr = null;
        }
        // Tell the server to drop the staging file this send left, so a
        // cancelled multi-gigabyte send does not park its bytes on disk.
        sendCleanup();
        finishQueue();
        showSendView("drop");
        fileInput.value = "";
        if (folderInput) folderInput.value = "";
    });

    btnNew.addEventListener("click", function () {
        pendingBatch = null;
        showSendView("drop");
        fileInput.value = "";
        if (folderInput) folderInput.value = "";
    });

    btnRetry.addEventListener("click", function () {
        pendingBatch = null;
        showSendView("drop");
        fileInput.value = "";
        if (folderInput) folderInput.value = "";
    });

    // --- DOWNLOAD ---
    // The list now carries a small workspace on top of the server's
    // files: a search box, a 1/2/4-per-row view switch, selection
    // checkboxes with a Download (n) button, and web-only folders to
    // sort files into (they live in localStorage - the PC's share
    // folder is never touched, and a file moved here is still the same
    // file on disk).
    var fileList = document.getElementById("file-list");
    var emptyMsg = document.getElementById("empty-msg");
    var emptyText = emptyMsg.querySelector("p");
    var emptyHint = emptyMsg.querySelector(".empty-hint");
    var btnRefresh = document.getElementById("btn-refresh");
    var searchInput = document.getElementById("search-input");
    var viewSwitch = document.getElementById("view-switch");
    var selectAllChk = document.getElementById("select-all");
    var btnDlSel = document.getElementById("btn-dl-sel");
    var dlSelCount = document.getElementById("dl-sel-count");
    var moveSelect = document.getElementById("move-select");
    var crumbRoot = document.getElementById("crumb-root");
    var crumbSep = document.getElementById("crumb-sep");
    var crumbFolder = document.getElementById("crumb-folder");
    var btnNewFolder = document.getElementById("btn-newfolder");
    var dlStatus = document.getElementById("dl-status");

    var serverFiles = [];
    var searchQuery = "";
    var selection = {};         // file name -> true

    // One level of folders; a file sits at Home or inside exactly one
    // folder, keyed by its server name. Placements of files the server
    // no longer lists are pruned on each refresh.
    var WEBFS_KEY = "opendrop.webfs.v1";
    var VIEW_KEY = "opendrop.webview";
    var webfs = { folders: {}, placements: {} };
    var currentFolder = null;   // folder id, or null for Home
    var viewMode = "list";

    function loadWebfs() {
        try {
            var parsed = JSON.parse(storeRead(WEBFS_KEY) || "{}");
            if (parsed && typeof parsed === "object") {
                if (parsed.folders && typeof parsed.folders === "object") {
                    webfs.folders = parsed.folders;
                }
                if (parsed.placements && typeof parsed.placements === "object") {
                    webfs.placements = parsed.placements;
                }
            }
        } catch (e) { /* corrupted: start from scratch */ }
        var stored = storeRead(VIEW_KEY);
        if (stored === "grid2" || stored === "grid4") viewMode = stored;
    }

    function saveWebfs() {
        storeWrite(WEBFS_KEY, JSON.stringify(webfs));
    }

    function pruneWebfs() {
        var known = {};
        serverFiles.forEach(function (f) { known[f.name] = true; });
        var changed = false;
        Object.keys(webfs.placements).forEach(function (name) {
            if (!known[name]) { delete webfs.placements[name]; changed = true; }
        });
        if (changed) saveWebfs();
    }

    function folderList() {
        return Object.keys(webfs.folders).map(function (id) {
            return { id: id, name: webfs.folders[id] };
        }).sort(function (a, b) {
            return a.name.localeCompare(b.name);
        });
    }

    function filesIn(folderId) {
        return serverFiles.filter(function (f) {
            return (webfs.placements[f.name] || null) === (folderId || null);
        });
    }

    function uniqueFolderName(base, exceptId) {
        var taken = {};
        folderList().forEach(function (f) {
            if (f.id !== exceptId) taken[f.name] = true;
        });
        if (!taken[base]) return base;
        var n = 2;
        while (taken[base + " " + n]) n++;
        return base + " " + n;
    }

    function newFolderId() {
        return "f" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
    }

    // Renaming without prompt(): one input takes the label's place, Enter
    // or a tap outside saves, Escape restores. prompt() is blocked in
    // some embedded views and reads badly on phones.
    function editNameInline(host, current, commit) {
        var input = document.createElement("input");
        input.type = "text";
        input.className = "folder-edit";
        input.value = current || "";
        input.maxLength = 40;
        input.draggable = false;
        host.textContent = "";
        host.appendChild(input);
        input.focus();
        input.select();
        var done = false;
        var finish = function (save) {
            if (done) return;
            done = true;
            var value = input.value.trim();
            if (save && value) commit(value);
            else renderList();
        };
        input.addEventListener("keydown", function (e) {
            if (e.key === "Enter") finish(true);
            else if (e.key === "Escape") finish(false);
            e.stopPropagation();
        });
        input.addEventListener("blur", function () { finish(true); });
    }

    function startRename(card) {
        var id = card.dataset.id;
        var nameEl = card.querySelector(".folder-name");
        editNameInline(nameEl, webfs.folders[id], function (value) {
            webfs.folders[id] = uniqueFolderName(value, id);
            saveWebfs();
            renderList();
        });
    }

    // Deleting a folder never touches a real file (they all go back
    // Home), but it still dissolves some organizing work - so the cross
    // arms first and deletes on the second tap. Chosen over
    // window.confirm(): a browser told to stop asking silently answers
    // "no" and the button would do nothing at all.
    var armedDelete = null;     // { id, btn, timer }

    function disarmDelete() {
        if (!armedDelete) return;
        window.clearTimeout(armedDelete.timer);
        if (armedDelete.btn) {
            armedDelete.btn.classList.remove("armed");
            armedDelete.btn.textContent = "\u2715";
        }
        armedDelete = null;
    }

    function armDelete(card) {
        var btn = card.querySelector('.folder-action[data-act="delete"]');
        if (!btn) return;
        if (armedDelete && armedDelete.btn === btn) {
            disarmDelete();
            deleteFolderNow(card.dataset.id);
            return;
        }
        disarmDelete();
        btn.classList.add("armed");
        btn.textContent = "\u2713";     // tick: "tap again to confirm"
        armedDelete = {
            id: card.dataset.id,
            btn: btn,
            timer: window.setTimeout(disarmDelete, 3500)
        };
    }

    function deleteFolderNow(id) {
        disarmDelete();
        delete webfs.folders[id];
        Object.keys(webfs.placements).forEach(function (name) {
            if (webfs.placements[name] === id) delete webfs.placements[name];
        });
        if (currentFolder === id) currentFolder = null;
        saveWebfs();
        renderList();
    }

    function downloadUrl(name) {
        return "/api/download/" + encodeURIComponent(name) + "?" + authQuery();
    }

    function buildFolderCard(folder, index) {
        var card = document.createElement("div");
        card.className = "folder-card";
        card.dataset.id = folder.id;
        card.dataset.drop = "folder";
        card.style.setProperty("--i", index);

        var glyph = document.createElement("span");
        glyph.className = "folder-icon";
        glyph.textContent = "\ud83d\udcc1";   // folder

        var name = document.createElement("p");
        name.className = "folder-name";
        name.textContent = folder.name;

        var count = document.createElement("span");
        count.className = "folder-count";
        count.textContent = String(filesIn(folder.id).length);

        var rename = document.createElement("button");
        rename.type = "button";
        rename.className = "folder-action";
        rename.dataset.act = "rename";
        rename.textContent = "\u270f";        // pencil
        rename.setAttribute("aria-label", t("files.rename"));

        var del = document.createElement("button");
        del.type = "button";
        del.className = "folder-action danger";
        del.dataset.act = "delete";
        del.textContent = "\u2715";           // cross
        del.setAttribute("aria-label", t("files.deleteFolder"));

        card.appendChild(glyph);
        card.appendChild(name);
        card.appendChild(count);
        card.appendChild(rename);
        card.appendChild(del);
        return card;
    }

    function buildBackCard(index) {
        var card = document.createElement("div");
        card.className = "back-card";
        card.dataset.drop = "root";
        card.style.setProperty("--i", index);

        var glyph = document.createElement("span");
        glyph.className = "folder-icon";
        glyph.textContent = "\u2b05";         // left arrow

        var name = document.createElement("span");
        name.className = "folder-name";
        name.textContent = t("files.root");

        card.appendChild(glyph);
        card.appendChild(name);
        return card;
    }

    function buildFileCard(file, index) {
        var card = document.createElement("div");
        card.className = "file-card";
        card.dataset.name = file.name;
        card.draggable = true;
        card.style.setProperty("--i", index);

        var check = document.createElement("label");
        check.className = "file-check";
        var box = document.createElement("input");
        box.type = "checkbox";
        box.checked = !!selection[file.name];
        check.appendChild(box);

        var info = document.createElement("div");
        info.className = "file-info";

        var name = document.createElement("p");
        name.className = "file-name";
        name.textContent = file.name;

        var size = document.createElement("p");
        size.className = "file-size";
        size.textContent = formatSize(file.size);

        info.appendChild(name);
        info.appendChild(size);

        var btn = document.createElement("a");
        btn.className = "btn-download";
        btn.textContent = t("files.download");
        btn.href = downloadUrl(file.name);
        // The row is what drags; the link only downloads.
        btn.draggable = false;

        card.appendChild(check);
        card.appendChild(info);
        card.appendChild(btn);
        return card;
    }

    function visibleNames() {
        var query = searchQuery.toLowerCase();
        return filesIn(currentFolder).filter(function (f) {
            return !query || f.name.toLowerCase().indexOf(query) >= 0;
        }).map(function (f) { return f.name; });
    }

    function renderCrumbs() {
        if (currentFolder) {
            crumbSep.style.display = "";
            crumbFolder.style.display = "";
            crumbFolder.textContent = webfs.folders[currentFolder] || "";
        } else {
            crumbSep.style.display = "none";
            crumbFolder.style.display = "none";
            crumbFolder.textContent = "";
        }
    }

    function renderMoveOptions() {
        while (moveSelect.options.length > 2) moveSelect.remove(2);
        folderList().forEach(function (folder) {
            if (folder.id === currentFolder) return;
            var option = document.createElement("option");
            option.value = folder.id;
            option.textContent = folder.name;
            moveSelect.appendChild(option);
        });
    }

    function renderSelectionUI() {
        var n = Object.keys(selection).length;
        dlSelCount.textContent = String(n);
        btnDlSel.disabled = n === 0;
        moveSelect.disabled = n === 0;
        var visible = visibleNames();
        var all = visible.length > 0 && visible.every(function (name) {
            return selection[name];
        });
        selectAllChk.checked = all;
        selectAllChk.disabled = visible.length === 0;
    }

    function syncVisibleChecks() {
        var boxes = fileList.querySelectorAll(".file-card .file-check input");
        boxes.forEach(function (box) {
            var card = box.closest(".file-card");
            box.checked = !!selection[card.dataset.name];
        });
    }

    function renderList() {
        var query = searchQuery.toLowerCase();
        var folders = folderList().filter(function (f) {
            return !query || f.name.toLowerCase().indexOf(query) >= 0;
        });
        var files = filesIn(currentFolder).filter(function (f) {
            return !query || f.name.toLowerCase().indexOf(query) >= 0;
        });

        fileList.className = "file-list" + (viewMode === "list" ? "" : " " + viewMode);
        fileList.innerHTML = "";
        var index = 0;
        if (currentFolder) fileList.appendChild(buildBackCard(index++));
        folders.forEach(function (folder) {
            fileList.appendChild(buildFolderCard(folder, index++));
        });
        files.forEach(function (file) {
            fileList.appendChild(buildFileCard(file, index++));
        });

        var nothing = !folders.length && !files.length;
        if (nothing) {
            emptyText.textContent = query ? t("files.noMatch") :
                (currentFolder ? t("files.emptyFolder") : t("files.empty"));
            emptyHint.style.display = (query || currentFolder) ? "none" : "";
        }
        emptyMsg.style.display = nothing ? "" : "none";
        fileList.style.display = nothing ? "none" : "";

        renderCrumbs();
        renderMoveOptions();
        renderSelectionUI();
    }

    function moveSelectionTo(folderId) {
        Object.keys(selection).forEach(function (name) {
            if (folderId) webfs.placements[name] = folderId;
            else delete webfs.placements[name];
        });
        selection = {};
        saveWebfs();
        renderList();
    }

    function flashStatus(message) {
        dlStatus.textContent = message;
        window.clearTimeout(flashStatus.timer);
        flashStatus.timer = window.setTimeout(function () {
            dlStatus.textContent = "";
        }, 3500);
    }

    function saveBlob(blob, filename) {
        var url = URL.createObjectURL(blob);
        var a = document.createElement("a");
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.setTimeout(function () { URL.revokeObjectURL(url); }, 10000);
    }

    function downloadSelected() {
        var names = Object.keys(selection);
        if (!names.length) return;
        if (names.length === 1) {
            var a = document.createElement("a");
            a.href = downloadUrl(names[0]);
            a.click();
            return;
        }
        // Several files: fetched one by one, then handed over as a
        // single zip built on this device.
        var total = names.length;
        var done = 0;
        btnDlSel.disabled = true;
        dlSelCount.textContent = "0/" + total;
        var chain = Promise.resolve([]);
        names.forEach(function (name) {
            chain = chain.then(function (acc) {
                return fetchWithTimeout(downloadUrl(name), null, 60000)
                    .then(function (r) {
                        if (!r.ok) throw new Error("http " + r.status);
                        return r.blob();
                    })
                    .then(function (blob) {
                        done++;
                        dlSelCount.textContent = done + "/" + total;
                        return acc.concat([{ name: name, file: blob }]);
                    });
            });
        });
        chain.then(function (entries) {
            return OpenDropZip.buildZip(entries);
        }).then(function (zipBlob) {
            saveBlob(zipBlob, "OpenDrop-" + total + "-files.zip");
        }).catch(function () {
            flashStatus(t("files.downloadError"));
        }).finally(function () {
            renderSelectionUI();
        });
    }

    loadWebfs();

    searchInput.addEventListener("input", function () {
        searchQuery = searchInput.value.trim();
        renderList();
    });

    viewSwitch.addEventListener("click", function (e) {
        var btn = e.target.closest(".view-btn");
        if (!btn) return;
        viewMode = btn.dataset.view;
        storeWrite(VIEW_KEY, viewMode);
        viewSwitch.querySelectorAll(".view-btn").forEach(function (b) {
            b.classList.toggle("active", b === btn);
        });
        renderList();
    });

    viewSwitch.querySelectorAll(".view-btn").forEach(function (b) {
        b.classList.toggle("active", b.dataset.view === viewMode);
    });

    selectAllChk.addEventListener("change", function () {
        var names = visibleNames();
        if (selectAllChk.checked) {
            names.forEach(function (name) { selection[name] = true; });
        } else {
            names.forEach(function (name) { delete selection[name]; });
        }
        syncVisibleChecks();
        renderSelectionUI();
    });

    btnDlSel.addEventListener("click", downloadSelected);

    moveSelect.addEventListener("change", function () {
        var value = moveSelect.value;
        moveSelect.value = "";
        if (!value) return;
        moveSelectionTo(value === "__root__" ? null : value);
    });

    crumbRoot.addEventListener("click", function () {
        if (!currentFolder) return;
        currentFolder = null;
        selection = {};
        renderList();
    });

    btnNewFolder.addEventListener("click", function () {
        if (currentFolder) return;   // folders live at Home
        var id = newFolderId();
        webfs.folders[id] = t("files.folderDefault");
        saveWebfs();
        renderList();
        // The new folder opens straight into its inline rename.
        var card = fileList.querySelector('.folder-card[data-id="' + id + '"]');
        if (card) startRename(card);
    });

    fileList.addEventListener("click", function (e) {
        var action = e.target.closest(".folder-action");
        if (!(action && action.dataset.act === "delete")) {
            // Any other click (here or elsewhere in the list) drops the
            // armed delete back to its resting cross.
            disarmDelete();
        }
        if (action) {
            var actionCard = action.closest(".folder-card");
            if (!actionCard) return;
            if (action.dataset.act === "rename") startRename(actionCard);
            else if (action.dataset.act === "delete") armDelete(actionCard);
            return;
        }
        var folderCard = e.target.closest(".folder-card");
        if (folderCard && !e.target.closest(".folder-edit")) {
            currentFolder = folderCard.dataset.id;
            selection = {};
            searchQuery = "";
            searchInput.value = "";
            renderList();
            return;
        }
        if (e.target.closest(".back-card")) {
            currentFolder = null;
            selection = {};
            renderList();
        }
    });

    fileList.addEventListener("change", function (e) {
        var box = e.target.closest(".file-check input");
        if (!box) return;
        var card = box.closest(".file-card");
        if (box.checked) selection[card.dataset.name] = true;
        else delete selection[card.dataset.name];
        renderSelectionUI();
    });

    // Drag files into folders with a pointer; phones use the Move to
    // select instead (HTML5 drag does not exist there).
    fileList.addEventListener("dragstart", function (e) {
        var card = e.target.closest(".file-card");
        if (!card) return;
        var name = card.dataset.name;
        if (!selection[name]) {
            selection = {};
            selection[name] = true;
            syncVisibleChecks();
            renderSelectionUI();
        }
        e.dataTransfer.setData("text/plain", Object.keys(selection).join("\n"));
        e.dataTransfer.effectAllowed = "move";
        card.classList.add("dragging");
    });

    fileList.addEventListener("dragend", function () {
        fileList.querySelectorAll(".dragging, .drop-hover").forEach(function (el) {
            el.classList.remove("dragging", "drop-hover");
        });
    });

    fileList.addEventListener("dragover", function (e) {
        var target = e.target.closest("[data-drop]");
        if (!target) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = "move";
        target.classList.add("drop-hover");
    });

    fileList.addEventListener("dragleave", function (e) {
        var target = e.target.closest("[data-drop]");
        if (target) target.classList.remove("drop-hover");
    });

    fileList.addEventListener("drop", function (e) {
        var target = e.target.closest("[data-drop]");
        if (!target) return;
        e.preventDefault();
        target.classList.remove("drop-hover");
        moveSelectionTo(target.dataset.drop === "root" ? null : target.dataset.id);
    });

    function loadFiles() {
        emptyMsg.style.display = "none";
        // First load: nothing on screen yet, show the placeholder. Later
        // refreshes keep the current rows visible until the answer
        // arrives, so the list never blinks.
        if (!fileList.querySelector(".file-card, .folder-card, .back-card")) {
            fileList.innerHTML = "";
            var loading = document.createElement("p");
            loading.className = "loading";
            loading.textContent = t("files.loading");
            fileList.appendChild(loading);
            fileList.style.display = "";
        }

        fetchWithTimeout("/api/files?" + authQuery(), null, 20000)
            .then(function (r) {
                if (r.status === 429) {
                    throw new Error("rate limit");
                }
                if (r.status === 401 || r.status === 403) {
                    throw new Error("session");
                }
                if (r.status >= 500) {
                    throw new Error("server");
                }
                return r.json();
            })
            .then(function (data) {
                if (data && data.error) {
                    throw new Error(data.code === 403 ? "session" : "server");
                }
                serverFiles = data.files || [];
                pruneWebfs();
                if (currentFolder && !webfs.folders[currentFolder]) {
                    currentFolder = null;
                }
                Object.keys(selection).forEach(function (name) {
                    var gone = !serverFiles.some(function (f) { return f.name === name; });
                    if (gone) delete selection[name];
                });
                renderList();
            })
            .catch(function (err) {
                fileList.innerHTML = "";
                if (err.message === "session") {
                    endSession(t("session.expired"));
                } else {
                    var msg = document.createElement("p");
                    msg.className = "loading";
                    if (err.message === "rate limit") {
                        msg.textContent = t("files.rateLimited");
                    } else if (err.message === "server") {
                        msg.textContent = t("files.serverError");
                    } else {
                        msg.textContent = t("files.loadError");
                    }
                    fileList.appendChild(msg);
                    fileList.style.display = "";
                }
            });
    }

    btnRefresh.addEventListener("click", function () {
        loadFiles();
    });
})();
