// Release notes shown once per version, in the app's own language.
// The pre-1.0 desktop shipped the same popup from a hand-written
// note file beside the changelog (its first line naming the version it
// described); here the copy for 1.0.0 was reviewed with the
// implementation plan and lives next to its version constant.
import type { Lang } from "./strings";

/** The version this note belongs to - must equal tauri.conf.json. */
export const WHATSNEW_VERSION = "1.2.1";

/** localStorage key: written once the note has been dismissed for `v`. */
export const whatsnewKey = (v: string) => `opendrop-whatsnew-${v}`;

export const WHATSNEW_TITLE: Record<Lang, string> = {
  fr: "Quoi de neuf dans OpenDrop 1.2.1",
  en: "What's new in OpenDrop 1.2.1",
};

export const WHATSNEW: Record<Lang, string[]> = {
  fr: [
    "Correctifs de sécurité : X-Forwarded-For ignoré sauf depuis un proxy local ; le registre d'appareils (64 max) refuse le débordement (409) au lieu d'évincer un appareil ; fenêtre d'appairage à usage unique ; envois distants bornés au total annoncé, avec rollback et libération immédiate du quota en cas d'échec.",
    "Mise à jour de sécurité : l'accès depuis le réseau local ne fait plus confiance à une simple adresse IP enregistrée ; le jeton d'appareil est exigé pour les réglages, l'appairage et la dissociation.",
    "Chemins durcis (Windows compris) : noms réservés, liens symboliques et traversées de dossier refusés ; les écritures de configuration et de jetons sont atomiques.",
    "Limites de ressources : plafonds sur les connexions et les compteurs de débit, quota global vérifié avant toute réception, y compris pour les envois distants.",
    "Application de bureau : vérification HTTPS et SHA-256 des mises à jour, lancement direct des liens sans cmd, dossiers autorisés pour ouvrir, renommer ou supprimer, politique de sécurité du contenu (CSP) et dépendances mises à jour.",
  ],
  en: [
    "Security fixes: X-Forwarded-For ignored unless from a local proxy; the device registry (64 max) refuses overflow (409) instead of evicting a device; single-use pairing window; remote sends capped at the announced total, with rollback and immediate quota release on failure.",
    "Security release: local-network access no longer trusts a bare registered IP address; the device token is required for settings, pairing and dissociation.",
    "Hardened paths (Windows included): reserved names, symlinks and folder traversal are refused; configuration and token writes are atomic.",
    "Resource limits: connection and rate-limiter caps, global quota checked before any data is received, including remote phone uploads.",
    "Desktop app: HTTPS and SHA-256 verification for updates, direct link launching without cmd, allowed folders for open/rename/delete actions, a Content Security Policy (CSP) and updated dependencies.",
  ],
};

/** The single button that closes the note for good (it writes the key). */
export const WHATSNEW_ACTION: Record<Lang, string> = {
  fr: "J'ai compris",
  en: "Got it",
};
