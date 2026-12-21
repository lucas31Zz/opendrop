// Release notes shown once per version, in the app's own language.
// The pre-1.0 desktop shipped the same popup from a hand-written
// note file beside the changelog (its first line naming the version it
// described); here the copy for 1.0.0 was reviewed with the
// implementation plan and lives next to its version constant.
import type { Lang } from "./strings";

/** The version this note belongs to - must equal tauri.conf.json. */
export const WHATSNEW_VERSION = "1.1.1";

/** localStorage key: written once the note has been dismissed for `v`. */
export const whatsnewKey = (v: string) => `opendrop-whatsnew-${v}`;

export const WHATSNEW_TITLE: Record<Lang, string> = {
  fr: "Quoi de neuf dans OpenDrop 1.1.1",
  en: "What's new in OpenDrop 1.1.1",
};

export const WHATSNEW: Record<Lang, string[]> = {
  fr: [
    "Version de maintenance : le binaire Windows a été reconstruit pour corriger un faux positif de Microsoft Defender qui pouvait mettre OpenDrop.exe en quarantaine. Aucun changement de fonctionnement.",
    "Accès distant depuis le téléphone : la page Distant affiche un code d'accès et les dossiers de destination ; l'onglet Distant du téléphone (toujours accessible même session verrouillée) montre les infos du PC en direct, capture chaque écran et envoie des fichiers vers les dossiers choisis.",
    "Vue en direct de l'écran : flux ~60 i/s avec capture d'écran et enregistrement vidéo, barre latérale repliable et aperçu avant l'envoi. Les enregistrements passent sur un flux plus net pendant la capture et sont réparés pour une lecture avec barre de progression et déplacement dans le temps.",
    "Nouvelle navigation : barre latérale dans l'app de bureau (Accueil / Distant) et onglets fixes en bas sur téléphone, avec une mise en page qui s'adapte du petit écran au plein écran.",
    "Les dossiers de destination se gèrent sur la page Distant (enregistrement automatique, 10 dossiers maximum par envoi) ; les Paramètres ne s'en occupent plus. Le code d'accès se change uniquement depuis le bureau et déconnecte les téléphones.",
  ],
  en: [
    "Maintenance release: the Windows binary was rebuilt to clear a Microsoft Defender false positive that could quarantine OpenDrop.exe. No behavior changes.",
    "Remote access from the phone: the Remote page shows an access code and destination folders; the phone's Remote tab (still reachable while the session is locked) shows live PC info, captures each monitor and sends files to the folders picked on the PC.",
    "Live screen view: ~60 fps stream with screenshot and recording controls, a collapsible side bar and review before sending. Recordings switch to a sharper stream while capturing and are repaired so the player has a real timeline and a working seek bar.",
    "New navigation: a side rail in the desktop app (Home / Remote) and fixed bottom tabs on phones, with a layout that adapts from small screens to full screen.",
    "Destination folders are managed on the Remote page (auto-saved, at most 10 per send) instead of Settings. The access code can only be changed from the desktop and disconnects every phone.",
  ],
};

/** The single button that closes the note for good (it writes the key). */
export const WHATSNEW_ACTION: Record<Lang, string> = {
  fr: "J'ai compris",
  en: "Got it",
};
