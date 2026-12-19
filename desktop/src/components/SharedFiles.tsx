// Block 7: the shared-files panel, transcribed from the pre-1.0 desktop
// app's MainWindow.axaml
// (Border.card + DockPanel, L664-739) and its code-behind handlers.
// Every button drives the REAL share folder through the Rust commands
// (list_files / rename_file / delete_files / put_back / import_files).
import { useCallback, useEffect, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { getCurrentWebview } from "@tauri-apps/api/webview";
import { Msg } from "../Msg";
import {
  ExternalLink,
  FilePlus,
  FolderOpen,
  Pencil,
  RefreshCw,
  Trash2,
  Undo2,
  Upload,
} from "lucide-react";
import { formatBytes, type T } from "../strings";

export type ShareFile = {
  name: string;
  size: number;
  full: string;
  origin: string | null;
  can_put_back: boolean;
};

export type FilesPayload = {
  path: string;
  missing: boolean;
  files: ShareFile[];
};

// Path.GetInvalidFileNameChars, the subset Windows refuses in a name.
const INVALID_CHARS = /[<>:"/\\|?*]/;

function namePreview(names: string[]): string {
  // MainWindow.NamePreview: five names, then "+N".
  const max = 5;
  const text = names.slice(0, max).join(", ");
  return names.length > max ? `${text} (+${names.length - max})` : text;
}

// The type tile shown at the left of each row (JPG / PDF / ZIP / MP4 / TXT).
function fileKind(name: string): { cls: string; label: string } {
  const dot = name.lastIndexOf(".");
  const ext = dot > 0 ? name.slice(dot + 1).toLowerCase() : "";
  if (["jpg", "jpeg", "png", "gif", "webp", "bmp", "svg", "heic", "avif"].includes(ext)) {
    return { cls: "tile-jpg", label: "JPG" };
  }
  if (ext === "pdf") return { cls: "tile-pdf", label: "PDF" };
  if (["zip", "rar", "7z", "tar", "gz"].includes(ext)) {
    return { cls: "tile-zip", label: "ZIP" };
  }
  if (["mp4", "mkv", "mov", "webm", "avi", "m4v"].includes(ext)) {
    return { cls: "tile-mp4", label: "MP4" };
  }
  if (["txt", "md", "csv", "doc", "docx", "rtf", "json"].includes(ext)) {
    return { cls: "tile-txt", label: "TXT" };
  }
  return { cls: "tile-other", label: (ext || "file").slice(0, 3).toUpperCase() };
}

export function SharedFiles({
  t,
  lang,
  refreshKey,
}: {
  t: T;
  lang: "fr" | "en";
  refreshKey: number;
}) {
  const [payload, setPayload] = useState<FilesPayload | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [hint, setHint] = useState("");
  const [busy, setBusy] = useState(false);
  const [dropping, setDropping] = useState(false);
  const anchorRef = useRef<number>(-1);
  const cardRef = useRef<HTMLDivElement>(null);

  const refresh = useCallback(async () => {
    try {
      const p = await invoke<FilesPayload>("list_files");
      setPayload(p);
      // Drop selections whose file is gone (deleted elsewhere, renamed...).
      setSelected((prev) => {
        const live = new Set(p.files.map((f) => f.name));
        const next = prev.filter((n) => live.has(n));
        return next.length === prev.length ? prev : next;
      });
    } catch {
      /* keep the previous listing */
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh, refreshKey]);

  // The desktop re-reads the folder on its 2 s poll; same rhythm here.
  useEffect(() => {
    const id = setInterval(() => void refresh(), 2000);
    return () => clearInterval(id);
  }, [refresh]);

  const files = payload?.files ?? [];
  const byName = (name: string) => files.find((f) => f.name === name);

  // ---------------------------------------------------------------- actions

  const importInto = useCallback(
    async (sources: string[], mode: "copy" | "move") => {
      setHint(t("Files.Adding"));
      setBusy(true);
      try {
        const r = await invoke<{ added: number; skipped: number; failed: number }>(
          "import_files",
          { sources, mode },
        );
        if (r.failed > 0) {
          await Msg.show(
            t("Files.AddTitle"),
            t("Files.AddFailed", String(r.added), String(r.failed)),
            t,
          );
        } else if (r.skipped > 0) {
          await Msg.show(
            t("Files.AddTitle"),
            t("Files.AddSkipped", String(r.added), String(r.skipped)),
            t,
          );
        }
      } catch (e) {
        await Msg.show(t("Err.Prefix"), String(e), t);
      } finally {
        setBusy(false);
        setHint("");
        await refresh();
      }
    },
    [refresh, t],
  );

  const addFiles = useCallback(async () => {
    if (payload?.missing) {
      await Msg.show(t("Label.SharedFiles"), t("Files.MissingFolder"), t);
      return;
    }
    const picked = await invoke<string[]>("pick_files");
    if (picked.length === 0) return;

    const choice = await Msg.choice(t("Files.AddTitle"), t("Files.CopyOrMove"), [
      { label: t("Files.Copy"), value: "copy", kind: "accent" },
      { label: t("Files.Move"), value: "move" },
      { label: t("Msg.Cancel"), value: "cancel" },
    ]);
    if (choice !== "copy" && choice !== "move") return;
    await importInto(picked, choice);
  }, [importInto, payload, t]);

  const renameSelected = useCallback(async () => {
    if (selected.length === 0) {
      await Msg.show(t("Label.SharedFiles"), t("Files.SelectAny"), t);
      return;
    }

    // --- one file: prompt with its own name -----------------------------
    if (selected.length === 1) {
      const file = byName(selected[0]);
      if (!file) return;
      const name = await Msg.input(
        t("Files.RenameTitle"),
        t("Files.RenamePrompt"),
        file.name,
        t,
      );
      if (name == null) return;
      const trimmed = name.trim();
      if (trimmed.length === 0 || trimmed === file.name) return;
      if (INVALID_CHARS.test(trimmed)) {
        await Msg.show(t("Files.RenameTitle"), t("Files.RenameInvalid"), t);
        return;
      }
      const result = await invoke<string>("rename_file", {
        old: file.name,
        new: trimmed,
      });
      if (result === "exists") {
        await Msg.show(t("Files.RenameTitle"), t("Files.RenameExists"), t);
      } else if (result === "ok") {
        setSelected([trimmed]);
      } else {
        await Msg.show(t("Files.RenameTitle"), `${t("Err.Prefix")} ${result}`, t);
      }
      await refresh();
      return;
    }

    // --- several files: one base name, numbered like the desktop -------
    const first = byName(selected[0]);
    const stem = first ? first.name.replace(/\.[^.]*$/, "") : "";
    const answer = await Msg.input(
      t("Files.RenameTitle"),
      t("Files.RenameBatchPrompt", String(selected.length)),
      stem,
      t,
    );
    if (answer == null) return;
    const base = answer.trim();
    if (base.length === 0) return;

    let failed = 0;
    const renamed: string[] = [];
    // Names taken by the other files plus the ones this batch already
    // assigned. A candidate equal to the file's OWN name is free (the
    // rename vacates it): checking the stale snapshot made the default
    // base name bump to " (2)" and collide on disk.
    const taken = new Set(files.map((f) => f.name.toLowerCase()));
    for (let i = 0; i < selected.length; i++) {
      const file = byName(selected[i]);
      if (!file) continue;
      taken.delete(file.name.toLowerCase());
      const dot = file.name.lastIndexOf(".");
      const ext = dot > 0 ? file.name.slice(dot) : "";
      let candidate = i === 0 ? `${base}${ext}` : `${base} (${i + 1})${ext}`;
      // UniquePath: a taken name gets " (2)", " (3)"... until free.
      let n = i + 1;
      while (taken.has(candidate.toLowerCase()) && n < 9999) {
        n++;
        candidate = `${base} (${n})${ext}`;
      }
      taken.add(candidate.toLowerCase());
      // Same name (the accepted default for the first file): nothing to
      // do - the Rust side would report "exists" on the case-insensitive
      // filesystem.
      if (candidate.toLowerCase() === file.name.toLowerCase()) {
        renamed.push(file.name);
        continue;
      }
      const result = await invoke<string>("rename_file", {
        old: file.name,
        new: candidate,
      });
      if (result === "ok") renamed.push(candidate);
      else failed++;
    }
    setSelected(renamed);
    if (failed > 0) {
      await Msg.show(
        t("Files.RenameTitle"),
        t("Files.RenameBatchFailed", String(failed)),
        t,
      );
    }
    await refresh();
  }, [files, refresh, selected, t]);

  const deleteSelected = useCallback(async () => {
    if (selected.length === 0) {
      await Msg.show(t("Label.SharedFiles"), t("Files.SelectAny"), t);
      return;
    }
    const answer = await Msg.confirm(
      t("Files.DeleteTitle"),
      t("Files.DeleteConfirm", String(selected.length), namePreview(selected)),
      t,
    );
    if (!answer) return;
    const failed = await invoke<number>("delete_files", { names: selected });
    setSelected([]);
    if (failed > 0) {
      await Msg.show(
        t("Files.DeleteTitle"),
        t("Files.DeleteFailed", String(failed)),
        t,
      );
    }
    await refresh();
  }, [refresh, selected, t]);

  const putBack = useCallback(
    async (file: ShareFile) => {
      const answer = await Msg.confirm(
        t("Files.PutBackTitle"),
        t("Files.PutBackConfirm", file.name, file.origin ?? ""),
        t,
      );
      if (!answer) return;
      try {
        await invoke<string>("put_back", { name: file.name });
      } catch (e) {
        await Msg.show(t("Files.PutBackTitle"), `${t("Err.Prefix")} ${e}`, t);
      }
      setSelected((prev) => prev.filter((n) => n !== file.name));
      await refresh();
    },
    [refresh, t],
  );

  const openFile = useCallback(
    async (file: ShareFile) => {
      try {
        await invoke("open_path", { path: file.full });
      } catch {
        await Msg.show(t("Label.SharedFiles"), t("Files.NotFound"), t);
        await refresh();
      }
    },
    [refresh, t],
  );

  // ------------------------------------------------------------ selection

  const clickRow = (index: number, name: string, e: React.MouseEvent) => {
    if (e.ctrlKey || e.metaKey) {
      setSelected((prev) =>
        prev.includes(name) ? prev.filter((n) => n !== name) : [...prev, name],
      );
      anchorRef.current = index;
    } else if (e.shiftKey && anchorRef.current >= 0) {
      const [a, b] = [anchorRef.current, index].sort((x, y) => x - y);
      setSelected(files.slice(a, b + 1).map((f) => f.name));
    } else {
      setSelected([name]);
      anchorRef.current = index;
    }
  };

  // Web file-manager selection: a select-all box (with the in-between
  // state), a tick per row, and every selected row tinted accent.
  const allRef = useRef<HTMLInputElement>(null);
  const allChecked = files.length > 0 && selected.length === files.length;
  useEffect(() => {
    if (allRef.current) {
      allRef.current.indeterminate = selected.length > 0 && !allChecked;
    }
  }, [selected.length, allChecked]);

  const toggleAll = () => {
    setSelected(allChecked ? [] : files.map((f) => f.name));
  };

  const toggleOne = (name: string) => {
    setSelected((prev) =>
      prev.includes(name) ? prev.filter((n) => n !== name) : [...prev, name],
    );
  };

  // --------------------------------------------------------- drag & drop

  useEffect(() => {
    // Tauri's own drag-drop (the webview suppresses the HTML5 one): the
    // event carries the real OS paths, which HTML5 never does. Drop
    // always COPIES (MainWindow.SharedFiles_Drop), folders included.
    const over = (x: number, y: number) => {
      const rect = cardRef.current?.getBoundingClientRect();
      if (!rect) return false;
      const dpr = window.devicePixelRatio || 1;
      const cx = x / dpr;
      const cy = y / dpr;
      return (
        cx >= rect.left && cx <= rect.right && cy >= rect.top && cy <= rect.bottom
      );
    };

    const unlisten = getCurrentWebview().onDragDropEvent((event) => {
      const pos = event.payload as { position?: { x: number; y: number } };
      if (event.payload.type === "leave") {
        setDropping(false);
        return;
      }
      if (event.payload.type === "enter" || event.payload.type === "over") {
        const p = pos.position;
        setDropping(!!p && over(p.x, p.y));
        return;
      }
      if (event.payload.type === "drop") {
        const p = pos.position;
        const inside = !!p && over(p.x, p.y);
        setDropping(false);
        const paths = (event.payload as { paths?: string[] }).paths ?? [];
        if (inside && paths.length > 0 && !busy) {
          void importInto(paths, "copy");
        }
      }
    });
    return () => {
      void unlisten.then((f) => f());
    };
  }, [busy, importInto]);

  // -------------------------------------------------------------- render

  return (
    <div
      ref={cardRef}
      className={`card files-panel flex min-h-0 flex-col ${dropping ? "dropping" : ""}`}
      style={{ margin: 0 }}
    >
      {/* Header: serif title + the drop hint where the eye already is. */}
      <div className="files-head">
        <h2 className="panel-title">{t("Label.SharedFiles")}</h2>
        <p className="panel-sub drop-hint">
          <Upload size={13} strokeWidth={1.8} aria-hidden />
          {t("Label.DropFilesHere")}
        </p>
      </div>

      {/* Actions: primary add (+ refresh) on top, rename/delete under it;
          the select-all box sits right above the list with the live
          count / selection badge. */}
      <div className="files-toolbar">
        <div className="files-primary-row">
          <button
            type="button"
            className="btn-accent files-add"
            disabled={busy}
            onClick={() => void addFiles()}
          >
            <FilePlus size={15} aria-hidden />
            {t("Btn.AddFiles")}
          </button>
          <button
            type="button"
            className="btn-icon files-refresh"
            title={t("Btn.Refresh")}
            aria-label={t("Btn.Refresh")}
            onClick={() => void refresh()}
          >
            <RefreshCw size={16} strokeWidth={1.8} aria-hidden />
          </button>
        </div>
        <div className="files-secondary-row">
          <button
            type="button"
            className="btn-small files-secondary"
            onClick={() => void renameSelected()}
          >
            <Pencil size={13} aria-hidden />
            {t("Btn.Rename")}
          </button>
          <button
            type="button"
            className="btn-small files-secondary"
            onClick={() => void deleteSelected()}
          >
            <Trash2 size={13} aria-hidden />
            {t("Btn.Delete")}
          </button>
        </div>
      </div>

      {payload?.missing ? (
        <p className="hint-danger mt-2.5 text-[11px]">{t("Files.MissingFolder")}</p>
      ) : null}
      {hint ? <p className="hint-muted mt-2.5 text-[11px]">{hint}</p> : null}

      {/* List header: select-all + count / selection summary. */}
      <div className="files-listhead">
        <label className="check-all" title={t("Files.SelectAll")}>
          <input
            ref={allRef}
            type="checkbox"
            checked={allChecked}
            aria-label={t("Files.SelectAll")}
            onChange={toggleAll}
          />
          <span className="checkbox" />
          <span>{t("Files.SelectAll")}</span>
        </label>
        {files.length > 0 || selected.length > 0 ? (
          <span className={`files-count${selected.length > 0 ? " has-sel" : ""}`}>
            {selected.length > 0
              ? selected.length === 1
                ? t("Files.SelectedOne")
                : t("Files.SelectedMany", String(selected.length))
              : files.length === 1
                ? t("Files.CountOne")
                : t("Files.CountMany", String(files.length))}
          </span>
        ) : null}
      </div>

      {/* The list itself (rows rise in with a small stagger). */}
      <div className="filelist min-h-0 flex-1 overflow-y-auto">
        {files.length === 0 ? (
          <div className="files-empty">
            <span className="files-empty-ico" aria-hidden>
              <FolderOpen size={22} strokeWidth={1.6} />
            </span>
            <p>{t("Files.Empty")}</p>
            <button
              type="button"
              className="btn-accent files-empty-add"
              disabled={busy}
              onClick={() => void addFiles()}
            >
              <FilePlus size={14} aria-hidden />
              {t("Btn.AddFiles")}
            </button>
          </div>
        ) : (
          files.map((file, i) => {
            const isSel = selected.includes(file.name);
            const kind = fileKind(file.name);
            return (
              <div
                key={file.full}
                className={`file-row${isSel ? " selected" : ""}`}
                style={{ animationDelay: `${Math.min(i, 8) * 45}ms` }}
                onClick={(e) => clickRow(i, file.name, e)}
                onDoubleClick={() => void openFile(file)}
              >
                <label
                  className="checkbox-wrap"
                  onClick={(e) => e.stopPropagation()}
                >
                  <input
                    type="checkbox"
                    checked={isSel}
                    aria-label={file.name}
                    onChange={() => toggleOne(file.name)}
                  />
                  <span className="checkbox sm" />
                </label>
                <span className={`tile ${kind.cls}`} aria-hidden>
                  {kind.label}
                </span>
                <div className="file-meta">
                  <span className="filename" title={file.name}>
                    {file.name}
                  </span>
                  <span className="filesize">{formatBytes(file.size, lang)}</span>
                </div>
                {file.can_put_back ? (
                  <button
                    type="button"
                    className="btn-small file-putback"
                    title={t("Btn.PutBack")}
                    onClick={(e) => {
                      e.stopPropagation();
                      void putBack(file);
                    }}
                    onDoubleClick={(e) => e.stopPropagation()}
                  >
                    <Undo2 size={12} aria-hidden />
                    <span className="putback-label">{t("Btn.PutBack")}</span>
                  </button>
                ) : null}
                {/* Explicit open affordance (same as double-click). */}
                <button
                  type="button"
                  className="row-open"
                  title={t("Btn.Open")}
                  aria-label={`${t("Btn.Open")} ${file.name}`}
                  onClick={(e) => {
                    e.stopPropagation();
                    void openFile(file);
                  }}
                  onDoubleClick={(e) => e.stopPropagation()}
                >
                  <ExternalLink size={13} strokeWidth={1.8} aria-hidden />
                </button>
              </div>
            );
          })
        )}
      </div>

      {/* Footer: folder path (the missing-folder warning sits above). */}
      <div className="files-foot">
        <FolderOpen size={12} strokeWidth={1.7} aria-hidden />
        <div className="ellipsis files-path" title={payload?.path ?? ""}>
          {payload?.path ?? ""}
        </div>
      </div>
    </div>
  );
}
