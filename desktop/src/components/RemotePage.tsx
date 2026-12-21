// Top-level Remote page: the PC-generated phone code and the destination
// folders the phone may pick from. This used to live in Settings; it is a
// page of its own now, reached from the side navigation. Every control
// drives the REAL remote.json / config.json through the Rust commands.
import { useCallback, useEffect, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { Msg } from "../Msg";
import { copyToClipboard } from "../clipboard";
import {
  Check,
  Copy,
  FolderOpen,
  RefreshCw,
  Trash2,
} from "lucide-react";
import type { T } from "../strings";

type RemoteState = {
  code?: string;
  active_sessions?: number;
  running?: boolean;
};

type RemoteConfig = {
  remote_destinations?: unknown;
};

export function RemotePage({
  t,
  running,
  downloadDir,
}: {
  t: T;
  /** Engine state, only used for the page's status pill. */
  running: boolean;
  /** Where the folder picker starts when nothing is configured yet. */
  downloadDir: string;
}) {
  const [remoteCode, setRemoteCode] = useState("");
  const [remoteSessions, setRemoteSessions] = useState(0);
  const [remoteHint, setRemoteHint] = useState("");
  const [copied, setCopied] = useState(false);
  const copiedTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [destFolders, setDestFolders] = useState<string[]>([]);
  const [foldersNote, setFoldersNote] = useState("");
  const foldersNoteTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const flashFoldersNote = useCallback((message: string) => {
    setFoldersNote(message);
    if (foldersNoteTimer.current) clearTimeout(foldersNoteTimer.current);
    foldersNoteTimer.current = setTimeout(() => setFoldersNote(""), 2200);
  }, []);

  useEffect(
    () => () => {
      if (copiedTimer.current) clearTimeout(copiedTimer.current);
      if (foldersNoteTimer.current) clearTimeout(foldersNoteTimer.current);
    },
    [],
  );

  // The folders live in config.json, saved by Settings or by this page.
  // Read them once on entry: the page is remounted on every visit.
  useEffect(() => {
    void (async () => {
      try {
        const c = await invoke<RemoteConfig>("get_config");
        setDestFolders(
          Array.isArray(c.remote_destinations)
            ? c.remote_destinations.filter(
                (p): p is string => typeof p === "string" && p.trim().length > 0,
              )
            : [],
        );
      } catch {
        /* keep the empty list */
      }
    })();
  }, []);

  // The code and connected-phone count refresh every 3 s while the page is
  // mounted, exactly like the old Settings tab.
  const loadRemote = useCallback(async () => {
    try {
      const r = await invoke<RemoteState>("remote_state");
      if (typeof r.code === "string") setRemoteCode(r.code);
      setRemoteSessions(Number(r.active_sessions) || 0);
      setRemoteHint("");
    } catch (e) {
      setRemoteHint(`${t("Err.Prefix")} ${String(e)}`);
    }
  }, [t]);

  useEffect(() => {
    void loadRemote();
    const id = setInterval(() => void loadRemote(), 3000);
    return () => clearInterval(id);
  }, [loadRemote]);

  const copyCode = useCallback(async () => {
    if (!remoteCode) return;
    await copyToClipboard(remoteCode);
    setCopied(true);
    if (copiedTimer.current) clearTimeout(copiedTimer.current);
    copiedTimer.current = setTimeout(() => setCopied(false), 1500);
  }, [remoteCode]);

  const rotateRemote = async () => {
    const answer = await Msg.confirm(t("Remote.Rotate"), t("Remote.RotateConfirm"), t);
    if (!answer) return;
    try {
      const r = await invoke<RemoteState>("remote_rotate");
      if (typeof r.code === "string") setRemoteCode(r.code);
      setRemoteSessions(0);
      setRemoteHint("");
    } catch (e) {
      setRemoteHint(`${t("Err.Prefix")} ${String(e)}`);
    }
  };

  // Destination folders are saved the moment they are added or removed
  // (no Save click needed): partial `save_config` merges over the file.
  const persistRemoteFolders = useCallback(
    async (next: string[]) => {
      try {
        await invoke("save_config", { config: { remote_destinations: next } });
        flashFoldersNote(t("Btn.Saved"));
      } catch (e) {
        flashFoldersNote(`${t("Err.Prefix")} ${String(e)}`);
      }
    },
    [flashFoldersNote, t],
  );

  const addDestFolder = async () => {
    try {
      const folder = await invoke<string | null>("pick_folder", {
        title: t("Remote.PickTitle"),
        initial: destFolders[destFolders.length - 1] || downloadDir,
      });
      if (folder == null) return;
      const key = folder.toLowerCase();
      if (destFolders.some((p) => p.toLowerCase() === key)) return;
      const next = [...destFolders, folder];
      setDestFolders(next);
      void persistRemoteFolders(next);
    } catch {
      /* dialog failure: keep the list */
    }
  };

  const removeDestFolder = (index: number) => {
    const next = destFolders.filter((_, i) => i !== index);
    setDestFolders(next);
    void persistRemoteFolders(next);
  };

  return (
    <div className="remote-page" id="RemotePage">
      <div className="remote-page-head">
        <div className="min-w-0">
          <h1 className="panel-title">{t("Remote.PageTitle")}</h1>
          <p className="panel-sub">{t("Remote.PageSub")}</p>
        </div>
        <span
          className={`status-pill ${running ? "state-running" : "state-stopped"}`}
        >
          <span className={`dot ${running ? "state-running" : "state-stopped"}`} />
          <span>{running ? t("Status.Running") : t("Status.Stopped")}</span>
        </span>
      </div>

      <div className="remote-grid">
        <section className="card remote-card">
          <div className="remote-card-head">
            <div className="field">{t("Remote.Code")}</div>
            <span className="remote-sessions">
              <span className="remote-sessions-dot" aria-hidden />
              {t("Remote.Connected", String(remoteSessions))}
            </span>
          </div>

          <div className="remote-code-row">
            <code className="remote-code" aria-label={t("Remote.Code")}>
              {remoteCode || "…"}
            </code>
            <button
              type="button"
              className={`btn-small remote-copy ${copied ? "copied" : ""}`}
              disabled={!remoteCode}
              onClick={() => void copyCode()}
            >
              {copied ? (
                <Check size={13} strokeWidth={2} aria-hidden />
              ) : (
                <Copy size={13} strokeWidth={1.8} aria-hidden />
              )}
              {copied ? t("Btn.Copied") : t("Btn.Copy")}
            </button>
          </div>

          <p className="muted-text remote-card-hint">{t("Remote.CodeHint")}</p>

          <div className="remote-card-actions">
            <button
              type="button"
              className="browse remote-rotate"
              onClick={() => void rotateRemote()}
            >
              <RefreshCw size={13} strokeWidth={1.8} aria-hidden />
              {t("Remote.Rotate")}
            </button>
          </div>
          {remoteHint ? (
            <p className="faint-text mt-2 text-[11px]">{remoteHint}</p>
          ) : null}
        </section>

        <section className="card remote-card remote-folders-card">
          <div className="field">{t("Remote.Folders")}</div>
          <p className="muted-text remote-card-hint">{t("Remote.FoldersHint")}</p>

          {destFolders.length === 0 ? (
            <p className="faint-text remote-empty">{t("Remote.NoFolders")}</p>
          ) : (
            <div className="remote-folder-list">
              {destFolders.map((folder, index) => (
                <div key={folder} className="remote-folder-row">
                  <FolderOpen
                    size={14}
                    strokeWidth={1.7}
                    className="remote-folder-icon"
                    aria-hidden
                  />
                  <span className="remote-folder-path ellipsis" title={folder}>
                    {folder}
                  </span>
                  <button
                    type="button"
                    className="remote-folder-remove"
                    title={t("Remote.Remove")}
                    aria-label={t("Remote.Remove")}
                    onClick={() => removeDestFolder(index)}
                  >
                    <Trash2 size={13} strokeWidth={1.8} aria-hidden />
                  </button>
                </div>
              ))}
            </div>
          )}

          <button
            type="button"
            className="browse remote-add-folder"
            onClick={() => void addDestFolder()}
          >
            <FolderOpen size={13} strokeWidth={1.8} aria-hidden />
            <span>{t("Remote.AddFolder")}</span>
          </button>
          <p className="faint-text mt-2 text-[11px]">{t("Remote.Limit")}</p>
          {foldersNote ? (
            <p className="faint-text mt-1 text-[11px]" role="status">
              {foldersNote}
            </p>
          ) : null}
        </section>
      </div>
    </div>
  );
}
