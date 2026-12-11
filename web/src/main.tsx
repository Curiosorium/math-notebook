import React, { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import "katex/dist/katex.min.css";
import { InkEditor } from "./InkEditor";
import { DiagramEditor } from "./DiagramEditor";
import { Reader } from "./Reader";
import { exportHtml } from "./export";
import {
  api,
  id as newId,
  block as newBlock,
  fenced,
  source,
  type Block,
  type BlockType,
  type Project,
  type Ink,
  type Diagram,
  type Execution,
} from "./types";
import "./style.css";

const names: Record<BlockType, string> = {
  text: "正文",
  code: "Python",
  ink: "手写",
  diagram: "图形",
  reference: "教材引用",
  image: "图片",
  unknown: "未知块（保留）",
};
function DocumentEditor() {
  const [project, setProject] = useState<Project | null>(null);
  const [dirty, setDirty] = useState(false);
  const [message, setMessage] = useState("正在读取文档…");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [running, setRunning] = useState(false);
  const [compute, setCompute] = useState(false);
  const [execution, setExecution] = useState<Execution | null>(null);
  const [executedCode, setExecutedCode] = useState("");
  const [history, setHistory] = useState<string[]>([]);
  const [editing, setEditing] = useState<Record<string, boolean>>({});
  const [login, setLogin] = useState(false);
  const [token, setToken] = useState("");
  const [draft, setDraft] = useState<Project | null>(null);
  const state = useRef({ project, dirty });
  state.current = { project, dirty };
  const generation = useRef(0);
  const dirtyRef = useRef(false);
  const saveLock = useRef(false);
  const load = useCallback(async () => {
    try {
      const status = await api<{ compute_enabled: boolean; authenticated: boolean }>("status");
      setCompute(status.compute_enabled);
      if (!status.authenticated) {
        setLogin(true);
        setMessage("请输入访问口令");
        return;
      }
      const data = await api<Project>("document");
      setProject(data);
      setDirty(false);
      dirtyRef.current = false;
      setMessage(`已读取 · 修订 ${data.revision}`);
      setError("");
      const cached = localStorage.getItem(`mathnb-draft:${data.project_id}`);
      if (cached) {
        try {
          const value = JSON.parse(cached) as Project;
          if (
            JSON.stringify(value.blocks) !== JSON.stringify(data.blocks) ||
            JSON.stringify(value.assets) !== JSON.stringify(data.assets)
          )
            setDraft(value);
          else localStorage.removeItem(`mathnb-draft:${data.project_id}`);
        } catch {
          localStorage.removeItem(`mathnb-draft:${data.project_id}`);
        }
      }
    } catch (e) {
      setError(String(e));
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  useEffect(() => {
    if (!project || !dirty) return;
    try {
      localStorage.setItem(`mathnb-draft:${project.project_id}`, JSON.stringify(project));
      setMessage("尚未保存 · 本机草稿已缓存");
    } catch {
      setError("浏览器草稿空间不足，请及时保存或下载项目。");
    }
  }, [project, dirty]);
  useEffect(() => {
    const before = (e: BeforeUnloadEvent) => {
      if (dirtyRef.current) {
        e.preventDefault();
        e.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", before);
    return () => window.removeEventListener("beforeunload", before);
  }, []);
  useEffect(() => {
    const timer = setInterval(async () => {
      if (saveLock.current || !state.current.project) return;
      try {
        const before = state.current.project;
        const data = await api<Project>("document");
        const current = state.current;
        if (saveLock.current || current.project?.revision !== before?.revision) return;
        if (
          data.revision !== current.project?.revision ||
          data.digest !== current.project?.digest
        ) {
          if (current.dirty)
            setError("另一客户端已保存新版本。你的本地编辑仍保留；请下载草稿后重新载入并合并。");
          else {
            setProject(data);
            setMessage(`已同步 · 修订 ${data.revision}`);
          }
        }
      } catch {
        /* Offline draft remains usable. */
      }
    }, 3000);
    return () => clearInterval(timer);
  }, []);
  function change(update: (p: Project) => Project) {
    generation.current++;
    dirtyRef.current = true;
    setProject((p) => (p ? update(p) : p));
    setDirty(true);
    setError("");
  }
  function updateBlock(block: Block) {
    change((p) => ({ ...p, blocks: p.blocks.map((b) => (b.id === block.id ? block : b)) }));
  }
  async function save() {
    const current = state.current.project;
    if (!current || saveLock.current) return;
    saveLock.current = true;
    setSaving(true);
    setError("");
    const at = generation.current;
    try {
      const data = await api<Project>("document", current);
      if (generation.current === at) {
        setProject(data);
        setDirty(false);
        dirtyRef.current = false;
        localStorage.removeItem(`mathnb-draft:${data.project_id}`);
        setMessage(`${data.merged ? "已保存并合并其它客户端修改" : "已保存"} · 修订 ${data.revision}`);
      } else {
        setProject((p) => (p ? { ...p, revision: data.revision, digest: data.digest } : p));
        setMessage("已保存提交时版本；后续编辑仍未保存");
      }
    } catch (e) {
      setError(String(e));
      setMessage("未保存 · 本地编辑仍保留");
    } finally {
      saveLock.current = false;
      setSaving(false);
    }
  }
  useEffect(() => {
    function hotkey(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key === "s") {
        e.preventDefault();
        void save();
      }
    }
    window.addEventListener("keydown", hotkey);
    return () => window.removeEventListener("keydown", hotkey);
  });
  async function run() {
    if (!project || running) return;
    setRunning(true);
    setError("");
    try {
      const blocks = project.blocks.filter((b) => b.type === "code");
      const signature = JSON.stringify(blocks.map((b) => [b.id, b.body]));
      setExecution(await api<Execution>("run", { blocks }));
      setExecutedCode(signature);
    } catch (e) {
      setError(String(e));
    } finally {
      setRunning(false);
    }
  }
  function add(type: BlockType) {
    const b = newBlock(type);
    change((p) => ({
      ...p,
      blocks: [...p.blocks, b],
      assets:
        type === "ink"
          ? {
              ...p.assets,
              [b.id]: { schema: "mathnb.ink", version: 1, id: b.id, unit: "doc", strokes: [] },
            }
          : type === "diagram"
            ? {
                ...p.assets,
                [b.id]: { schema: "mathnb.diagram", version: 1, id: b.id, objects: [] },
              }
            : p.assets,
    }));
    setEditing((e) => ({ ...e, [b.id]: true }));
    setTimeout(
      () => document.getElementById(b.id)?.scrollIntoView({ behavior: "smooth", block: "center" }),
      0,
    );
  }
  async function upload(b: Block, file: File | undefined) {
    if (!file) return;
    try {
      const response = await fetch("/api/upload", {
        method: "POST",
        headers: {
          "Content-Type": "application/octet-stream",
          "X-Filename": encodeURIComponent(file.name),
        },
        body: file,
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error);
      updateBlock({
        ...b,
        ref: data.ref,
        title: b.title || file.name,
        attrs: { ...b.attrs, filename: file.name, ...(b.type === "reference" ? { page: 1 } : {}) },
      });
    } catch (e) {
      setError(String(e));
    }
  }
  function move(index: number, delta: number) {
    change((p) => {
      const blocks = [...p.blocks];
      const other = index + delta;
      if (other < 0 || other >= blocks.length) return p;
      [blocks[index], blocks[other]] = [blocks[other], blocks[index]];
      return { ...p, blocks };
    });
  }
  function downloadDraft() {
    if (!project) return;
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(project, null, 2)], { type: "application/json" }),
    );
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "mathnb-unsaved-draft.json";
    anchor.click();
    URL.revokeObjectURL(url);
  }
  if (login)
    return (
      <main className="login">
        <h1>Math Notebook</h1>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await api("login", { token });
              setToken("");
              setLogin(false);
              await load();
            } catch (e) {
              setError(String(e));
            }
          }}
        >
          <label>
            访问口令
            <input
              aria-label="访问口令"
              type="password"
              value={token}
              onChange={(e) => setToken(e.target.value)}
            />
          </label>
          <button>打开工作台</button>
        </form>
        {error && <p role="alert">{error}</p>}
      </main>
    );
  return (
    <>
      <header className="document-header">
        <div>
          <span className="eyebrow">MATH NOTEBOOK</span>
          <h1>数学笔记本</h1>
          <span role="status">{message}</span>
        </div>
        <div className="header-actions">
          <button className="primary" disabled={!project || saving} onClick={() => void save()}>
            {saving ? "保存中…" : "保存文档"}
          </button>
          <button disabled={!project || !compute || running} onClick={() => void run()}>
            {running ? "计算中…" : "运行 Python"}
          </button>
          <button
            disabled={!project}
            onClick={() => {
              if (dirty && !confirm("重新载入会替换当前编辑。本机草稿仍会保留，是否继续？")) return;
              void load();
            }}
          >
            重新载入
          </button>
          <button disabled={!project} onClick={downloadDraft}>
            下载当前草稿
          </button>
          <a href="/api/backup" download>
            下载项目备份
          </a>
          <button
            onClick={() => {
              void exportHtml().catch((e) => setError(String(e)));
            }}
          >
            导出 HTML
          </button>
          <button onClick={() => window.print()}>打印 / PDF</button>
        </div>
      </header>
      <main>
        {!compute && <p className="notice">计算已关闭。正文、手写、图形和引用仍可编辑与保存。</p>}
        {error && (
          <div role="alert" className="error">
            {error}
          </div>
        )}
        {draft && (
          <div className="notice">
            发现本机未保存草稿。
            <button
              onClick={() => {
                setProject(draft);
                setDraft(null);
                setDirty(true);
                dirtyRef.current = true;
                generation.current++;
              }}
            >
              恢复草稿
            </button>
            <button
              onClick={() => {
                if (project) localStorage.removeItem(`mathnb-draft:${project.project_id}`);
                setDraft(null);
              }}
            >
              放弃草稿
            </button>
          </div>
        )}
        {project && (
          <>
            <div className="document-controls">
              <label>
                页面宽度
                <select
                  aria-label="页面宽度"
                  value={String(project.settings.width || "comfortable")}
                  onChange={(e) =>
                    change((p) => ({ ...p, settings: { ...p.settings, width: e.target.value } }))
                  }
                >
                  <option value="comfortable">舒适</option>
                  <option value="wide">宽屏</option>
                </select>
              </label>
              <button
                onClick={async () => {
                  try {
                    setHistory(await api<string[]>("history"));
                  } catch (e) {
                    setError(String(e));
                  }
                }}
              >
                版本记录
              </button>
              {history.length > 0 && (
                <select
                  aria-label="恢复版本"
                  defaultValue=""
                  onChange={async (e) => {
                    if (
                      !e.target.value ||
                      !confirm("恢复该历史版本并创建新修订？当前未保存编辑会被替换。")
                    )
                      return;
                    try {
                      const data = await api<Project>("restore", {
                        revision: project.revision,
                        digest: project.digest,
                        version: e.target.value,
                      });
                      setProject(data);
                      setDirty(false);
                      dirtyRef.current = false;
                      setMessage(`已恢复为新修订 ${data.revision}`);
                      setHistory([]);
                    } catch (e) {
                      setError(String(e));
                    }
                  }}
                >
                  <option value="">选择历史版本…</option>
                  {history.map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              )}
            </div>
            <article className={project.settings.width === "wide" ? "wide" : ""}>
              {project.blocks.map((b, index) => (
                <section
                  id={b.id}
                  data-block-id={b.id}
                  data-block-type={b.type}
                  className="block"
                  key={b.id}
                >
                  <div className="block-toolbar">
                    <span>
                      {names[b.type]} {b.kind && `· ${b.kind}`}
                    </span>
                    <a href={`#${b.id}`} aria-label="块链接">
                      ¶
                    </a>
                    <button
                      aria-label={`上移${names[b.type]}`}
                      disabled={index === 0}
                      onClick={() => move(index, -1)}
                    >
                      ↑
                    </button>
                    <button
                      aria-label={`下移${names[b.type]}`}
                      disabled={index === project.blocks.length - 1}
                      onClick={() => move(index, 1)}
                    >
                      ↓
                    </button>
                    {b.type !== "unknown" && (
                      <button
                        aria-label={`删除${names[b.type]}`}
                        onClick={() => {
                          if (confirm("删除此块？原始资产会保留在项目备份中。"))
                            change((p) => ({
                              ...p,
                              blocks: p.blocks.filter((x) => x.id !== b.id),
                            }));
                        }}
                      >
                        删除
                      </button>
                    )}
                  </div>
                  {b.type === "text" ? (
                    <>
                      <div className="tools">
                        <button onClick={() => setEditing((v) => ({ ...v, [b.id]: !v[b.id] }))}>
                          {editing[b.id] ? "预览正文" : "编辑正文"}
                        </button>
                        <select
                          aria-label="正文类型"
                          value={b.kind}
                          onChange={(e) => updateBlock({ ...b, kind: e.target.value })}
                        >
                          {["", "definition", "theorem", "lemma", "proof", "example", "remark"].map(
                            (k) => (
                              <option key={k} value={k}>
                                {k || "普通正文"}
                              </option>
                            ),
                          )}
                        </select>
                      </div>
                      {editing[b.id] ? (
                        <textarea
                          aria-label="Markdown 正文"
                          className="text-editor"
                          value={b.body}
                          onChange={(e) => updateBlock({ ...b, body: e.target.value })}
                        />
                      ) : (
                        <div className="prose">
                          <Markdown
                            remarkPlugins={[remarkGfm, remarkMath]}
                            rehypePlugins={[rehypeKatex]}
                          >
                            {b.body || "点击“编辑正文”开始书写。"}
                          </Markdown>
                        </div>
                      )}
                    </>
                  ) : b.type === "code" ? (
                    <>
                      <textarea
                        aria-label="Python 代码"
                        className="code-editor"
                        spellCheck={false}
                        value={source(b.body)}
                        onChange={(e) => updateBlock({ ...b, body: fenced(e.target.value) })}
                      />
                      {execution &&
                        executedCode !==
                          JSON.stringify(
                            project.blocks
                              .filter((x) => x.type === "code")
                              .map((x) => [x.id, x.body]),
                          ) && <small>代码已修改，以下保留的是上次运行结果。</small>}
                      {execution?.cells[b.id] && (
                        <pre
                          data-testid="cell-output"
                          className={execution.cells[b.id].error ? "error" : "output"}
                        >
                          {execution.cells[b.id].error || execution.cells[b.id].output}
                        </pre>
                      )}
                    </>
                  ) : b.type === "ink" ? (
                    <InkEditor
                      value={
                        (project.assets[b.id] || {
                          schema: "mathnb.ink",
                          version: 1,
                          id: b.id,
                          unit: "doc",
                          strokes: [],
                        }) as Ink
                      }
                      onChange={(value) =>
                        change((p) => ({ ...p, assets: { ...p.assets, [b.id]: value } }))
                      }
                    />
                  ) : b.type === "diagram" ? (
                    <DiagramEditor
                      value={
                        (project.assets[b.id] || {
                          schema: "mathnb.diagram",
                          version: 1,
                          id: b.id,
                          objects: [],
                        }) as Diagram
                      }
                      onChange={(value) =>
                        change((p) => ({ ...p, assets: { ...p.assets, [b.id]: value } }))
                      }
                    />
                  ) : b.type === "reference" || b.type === "image" ? (
                    <>
                      <div className="tools">
                        <input
                          aria-label={b.type === "reference" ? "选择教材" : "选择图片"}
                          type="file"
                          accept={
                            b.type === "reference" ? ".pdf,.epub" : ".png,.jpg,.jpeg,.webp,.gif"
                          }
                          onChange={(e) => void upload(b, e.target.files?.[0])}
                        />
                        <input
                          aria-label="资产标题"
                          placeholder="标题"
                          value={b.title}
                          onChange={(e) => updateBlock({ ...b, title: e.target.value })}
                        />
                      </div>
                      {b.type === "reference" ? (
                        <Reader block={b} onChange={updateBlock} />
                      ) : (
                        b.ref && (
                          <figure>
                            <img
                              src={`/api/asset?ref=${encodeURIComponent(b.ref)}`}
                              alt={b.title}
                            />
                            <figcaption>{b.title}</figcaption>
                          </figure>
                        )
                      )}
                    </>
                  ) : (
                    <pre>{b.raw.join("\n")}</pre>
                  )}
                </section>
              ))}
            </article>
            <nav className="add-block" aria-label="插入块">
              {(["text", "code", "ink", "diagram", "reference", "image"] as BlockType[]).map(
                (t) => (
                  <button key={t} onClick={() => add(t)}>
                    ＋ {names[t]}
                  </button>
                ),
              )}
            </nav>
            {execution && (execution.stdout || execution.stderr) && (
              <section className="console">
                <h2>计算日志</h2>
                <pre>
                  {execution.stdout}
                  {execution.stderr}
                </pre>
              </section>
            )}
          </>
        )}
      </main>
      <footer>
        Markdown 与原始资产是文档本体。Python 仅在主动运行时参与计算。{" "}
        <a href="/third-party-notices.txt">开源组件许可</a>
      </footer>
    </>
  );
}


type CourseKind = "course" | "competition" | "self-study" | "research";
type DayStatus = "planned" | "learning" | "submitted" | "completed" | "review";
type AcademyDay = {
  id: string; number: number; title: string; topics: string; reading: string;
  assignment: string; status: DayStatus; notes: string;
};
type AcademyCourse = {
  id: string; title: string; kind: CourseKind; status: string; target_date: string;
  weekly_hours: string; days_per_week: string; current_level: string; goal: string;
  books: string[]; overview: string; days: AcademyDay[]; created_at: string; updated_at: string;
};
type SyllabusImportResult = {
  source: string; source_id: string; section_count: number; topic_count: number;
  markdown: string; pdf_source?: string; page_count?: number; extracted_characters?: number;
  sections: Array<{title:string;topics:string[];source_lines:number[]}>;
};
const emptyCourseDraft = {
  title: "", kind: "course" as CourseKind, target_date: "", weekly_hours: "6",
  days_per_week: "5", current_level: "", goal: "", books: "", overview: "",
};
const dayStatusLabels: Record<DayStatus, string> = {
  planned: "待学习", learning: "学习中", submitted: "已提交", completed: "已完成", review: "需要复习",
};

function Academy() {
  const [courses, setCourses] = useState<Array<Pick<AcademyCourse, "id" | "title" | "kind" | "status" | "target_date" | "updated_at"> & {day_count:number;completed_days:number}>>([]);
  const [selectedId, setSelectedId] = useState("");
  const [course, setCourse] = useState<AcademyCourse | null>(null);
  const [creating, setCreating] = useState(false);
  const [createDraft, setCreateDraft] = useState(emptyCourseDraft);
  const [booksText, setBooksText] = useState("");
  const [syllabusText, setSyllabusText] = useState("");
  const [syllabusResult, setSyllabusResult] = useState<SyllabusImportResult | null>(null);
  const [importingSyllabus, setImportingSyllabus] = useState(false);
  const [addingDay, setAddingDay] = useState(false);
  const [dayDraft, setDayDraft] = useState({title:"",topics:"",reading:"",assignment:""});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadCourses = useCallback(async () => {
    setLoading(true);
    try {
      const rows = await api<typeof courses>("academy/courses");
      setCourses(rows);
      if (selectedId && !rows.some((row) => row.id === selectedId)) setSelectedId("");
    } catch (e) { setError(String(e)); }
    finally { setLoading(false); }
  }, [selectedId]);

  useEffect(() => { void loadCourses(); }, [loadCourses]);

  useEffect(() => {
    if (!selectedId) { setCourse(null); return; }
    let alive = true;
    setCourse(null);
    api<AcademyCourse>("academy/course?id=" + encodeURIComponent(selectedId))
      .then((data) => {
        if (!alive) return;
        setCourse(data);
        setBooksText(data.books.join("\n"));
        setError("");
      })
      .catch((e) => { if (alive) setError(String(e)); });
    return () => { alive = false; };
  }, [selectedId]);

  function updateCourse<K extends keyof AcademyCourse>(key: K, value: AcademyCourse[K]) {
    setCourse((current) => current ? { ...current, [key]: value } : current);
  }
  function updateDay(dayId: string, patch: Partial<AcademyDay>) {
    setCourse((current) => current ? {
      ...current, days: current.days.map((day) => day.id === dayId ? { ...day, ...patch } : day),
    } : current);
  }
  async function createCourse(e: React.FormEvent) {
    e.preventDefault();
    if (!createDraft.title.trim()) return;
    setSaving(true); setError("");
    try {
      const created = await api<AcademyCourse>("academy/courses", {
        ...createDraft,
        books: createDraft.books.split("\n").map((x) => x.trim()).filter(Boolean),
      });
      setCreateDraft(emptyCourseDraft);
      setCreating(false);
      await loadCourses();
      setSelectedId(created.id);
      setMessage("课程项目已保存为本地 Markdown 文件。");
    } catch (e) { setError(String(e)); }
    finally { setSaving(false); }
  }
  async function saveCourse() {
    if (!course) return;
    setSaving(true); setError("");
    try {
      const saved = await api<AcademyCourse>("academy/course", {
        ...course, books: booksText.split("\n").map((x) => x.trim()).filter(Boolean),
      });
      setCourse(saved);
      await loadCourses();
      setMessage("已保存到本地工作区 · " + new Date(saved.updated_at).toLocaleString());
    } catch (e) { setError(String(e)); }
    finally { setSaving(false); }
  }
  async function addDay(e: React.FormEvent) {
    e.preventDefault();
    if (!course || !dayDraft.title.trim()) return;
    const next: AcademyDay = {
      id: newId(), number: Math.max(0, ...course.days.map((d) => d.number)) + 1,
      title: dayDraft.title.trim(), topics: dayDraft.topics, reading: dayDraft.reading,
      assignment: dayDraft.assignment, status: "planned", notes: "",
    };
    const updated = { ...course, days: [...course.days, next] };
    setSaving(true); setError("");
    try {
      const saved = await api<AcademyCourse>("academy/course", updated);
      setCourse(saved); await loadCourses();
      setDayDraft({title:"",topics:"",reading:"",assignment:""});
      setAddingDay(false); setMessage("已创建 Day " + next.number + "，并生成独立 Markdown 文件。");
    } catch (e) { setError(String(e)); }
    finally { setSaving(false); }
  }
  async function archiveCourse() {
    if (!course || !confirm("将这个课程项目归档？文件不会删除。")) return;
    setSaving(true);
    try {
      await api<AcademyCourse>("academy/archive", {id:course.id});
      setSelectedId(""); await loadCourses(); setMessage("课程已归档，原始文件保留。");
    } catch (e) { setError(String(e)); }
    finally { setSaving(false); }
  }

  async function importSyllabus() {
    if (!course || !syllabusText.trim()) return;
    setImportingSyllabus(true); setError(""); setSyllabusResult(null);
    try {
      const result = await api<SyllabusImportResult>("academy/import-syllabus", {
        id: course.id, text: syllabusText,
      });
      setSyllabusResult(result);
      setMessage("考纲原文已单独归档，识别出 " + result.section_count + " 个章节和 " + result.topic_count + " 个知识条目。");
    } catch (e) { setError(String(e)); }
    finally { setImportingSyllabus(false); }
  }

  async function importSyllabusPdf(file: File) {
    if (!course) return;
    if (file.size > 32 * 1024 * 1024) {setError("PDF 超过 32 MiB 限制。");return;}
    setImportingSyllabus(true); setError(""); setSyllabusResult(null);
    try {
      const response = await fetch("/api/academy/import-syllabus-pdf", {
        method: "POST",
        headers: {"Content-Type":"application/pdf","X-Course-Id":course.id},
        body: file,
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "PDF 导入失败");
      setSyllabusResult(result as SyllabusImportResult);
      setMessage("PDF 已保存原件并提取 " + result.page_count + " 页文字，识别出 " + result.section_count + " 个章节和 " + result.topic_count + " 个知识条目。");
    } catch (e) {setError(String(e));}
    finally {setImportingSyllabus(false);}
  }
  function appendParsedSyllabus() {
    if (!course || !syllabusResult) return;
    const heading = "\n\n# Imported exam syllabus\n\n";
    updateCourse("overview", (course.overview.trim() ? course.overview.trim() + heading : "") + syllabusResult.markdown);
    setMessage("结构化考纲已加入编辑区；请检查后点击保存课程。");
  }

  return (
    <main className="academy-page">
      <div className="academy-heading">
        <div><div className="eyebrow">PLAN · ORGANIZE · LEARN</div><h1>课程学院</h1>
          <p>把竞赛考纲、教材和每日学习任务组织成一门可持续推进的课程。</p></div>
        <button className="welcome-action" onClick={() => {setCreating(true);setSelectedId("");setCourse(null);setError("");}}>＋ 新建学习项目</button>
      </div>
      {error && <div className="academy-alert" role="alert">{error}</div>}
      {message && <div className="academy-message" role="status">{message}</div>}
      <div className="academy-layout">
        <aside className="course-rail">
          <div className="course-rail-heading"><strong>MY COURSES</strong><span>{courses.length}</span></div>
          {loading && <p className="academy-muted">正在读取本地课程…</p>}
          {!loading && courses.length === 0 && <p className="academy-muted">还没有课程项目。创建第一门课程吧。</p>}
          {courses.map((item) => (
            <button key={item.id} className={"course-list-item " + (selectedId === item.id ? "selected" : "")}
              onClick={() => {setCreating(false);setSelectedId(item.id);setMessage("");}}>
              <span className="course-kind">{item.kind === "competition" ? "竞赛备考" : item.kind === "research" ? "研究项目" : item.kind === "self-study" ? "自主学习" : "课程"}</span>
              <strong>{item.title}</strong>
              <span className="course-list-meta">{item.day_count} 个学习日 · {item.completed_days} 天完成</span>
              <span className="course-progress"><i style={{width: (item.day_count ? item.completed_days/item.day_count*100 : 0) + "%"}} /></span>
            </button>
          ))}
        </aside>
        <section className="academy-workspace">
          {creating ? (
            <form className="academy-form" onSubmit={createCourse}>
              <div className="form-eyebrow">NEW LEARNING PROJECT</div>
              <h2>建立一门新课程</h2>
              <p className="academy-muted">先记录目标、基础和书目。教学大纲可以随后导入或由 AI 起草，再由你审核。</p>
              <label>课程 / 竞赛名称<input autoFocus required value={createDraft.title} onChange={(e)=>setCreateDraft({...createDraft,title:e.target.value})} placeholder="例如：计算数学竞赛备考" /></label>
              <div className="academy-form-grid">
                <label>项目类型<select value={createDraft.kind} onChange={(e)=>setCreateDraft({...createDraft,kind:e.target.value as CourseKind})}>
                  <option value="course">系统课程</option><option value="competition">竞赛备考</option><option value="self-study">自主学习</option><option value="research">研究项目</option>
                </select></label>
                <label>目标日期<input type="date" value={createDraft.target_date} onChange={(e)=>setCreateDraft({...createDraft,target_date:e.target.value})}/></label>
                <label>每周学习小时<input value={createDraft.weekly_hours} onChange={(e)=>setCreateDraft({...createDraft,weekly_hours:e.target.value})} placeholder="6"/></label>
                <label>每周学习天数<input value={createDraft.days_per_week} onChange={(e)=>setCreateDraft({...createDraft,days_per_week:e.target.value})} placeholder="5"/></label>
              </div>
              <label>目前的数学基础<textarea rows={2} value={createDraft.current_level} onChange={(e)=>setCreateDraft({...createDraft,current_level:e.target.value})} placeholder="例如：微积分、线性代数；尚未系统学习数值分析。"/></label>
              <label>学习目标<textarea rows={3} value={createDraft.goal} onChange={(e)=>setCreateDraft({...createDraft,goal:e.target.value})} placeholder="希望最终能够掌握什么？准备参加什么考试？"/></label>
              <label>推荐教材 / 书目（一行一本）<textarea rows={3} value={createDraft.books} onChange={(e)=>setCreateDraft({...createDraft,books:e.target.value})} placeholder="Numerical Analysis — Burden & Faires&#10;..."/></label>
              <label>考纲 / 初始大纲<textarea rows={5} value={createDraft.overview} onChange={(e)=>setCreateDraft({...createDraft,overview:e.target.value})} placeholder="可以先粘贴考纲、课程范围或你已经整理好的大纲 Markdown。"/></label>
              <div className="academy-form-actions"><button type="button" className="quiet-button" onClick={()=>setCreating(false)}>取消</button><button className="welcome-action" disabled={saving}>{saving ? "保存中…" : "创建本地课程 →"}</button></div>
            </form>
          ) : course ? (
            <div className="course-editor">
              <div className="course-editor-top">
                <div><div className="form-eyebrow">COURSE FILE · MARKDOWN</div><h2>{course.title}</h2><p className="academy-muted">创建于 {new Date(course.created_at).toLocaleDateString()} · 修改于 {new Date(course.updated_at).toLocaleDateString()}</p></div>
                <div className="course-editor-actions"><button className="quiet-button" onClick={archiveCourse} disabled={saving}>归档</button><button className="welcome-action" onClick={saveCourse} disabled={saving}>{saving ? "保存中…" : "保存课程"}</button></div>
              </div>
              <div className="course-edit-grid">
                <label>课程名称<input value={course.title} onChange={(e)=>updateCourse("title",e.target.value)}/></label>
                <label>项目状态<select value={course.status} onChange={(e)=>updateCourse("status",e.target.value)}><option value="planning">规划中</option><option value="active">进行中</option><option value="paused">暂停</option><option value="completed">已完成</option><option value="archived">已归档</option></select></label>
                <label>目标日期<input type="date" value={course.target_date} onChange={(e)=>updateCourse("target_date",e.target.value)}/></label>
                <label>每周学习小时<input value={course.weekly_hours} onChange={(e)=>updateCourse("weekly_hours",e.target.value)}/></label>
                <label>每周学习天数<input value={course.days_per_week} onChange={(e)=>updateCourse("days_per_week",e.target.value)}/></label>
                <label className="wide-field">当前基础<textarea rows={2} value={course.current_level} onChange={(e)=>updateCourse("current_level",e.target.value)}/></label>
                <label className="wide-field">学习目标<textarea rows={3} value={course.goal} onChange={(e)=>updateCourse("goal",e.target.value)}/></label>
                <label className="wide-field">推荐教材 / 书目（一行一本）<textarea rows={3} value={booksText} onChange={(e)=>setBooksText(e.target.value)}/></label>
                <label className="wide-field">考纲与课程大纲（Markdown）<textarea className="syllabus-editor" rows={9} value={course.overview} onChange={(e)=>updateCourse("overview",e.target.value)} placeholder="# Syllabus&#10;&#10;在这里整理考纲、章节安排和阶段目标。"/></label>
              </div>
              <section className="syllabus-import">
                <div className="syllabus-import-heading"><div><div className="form-eyebrow">SOURCE IMPORT · REVIEW REQUIRED</div><h3>导入考试大纲</h3><p>粘贴考纲文本。系统会保留原文，并按章节标题和列表结构提取知识条目；不会自动补写缺失内容。</p></div><span className="source-stamp">ORIGINAL KEPT</span></div>
                <label>考纲原文<textarea rows={6} value={syllabusText} onChange={(e)=>{setSyllabusText(e.target.value);setSyllabusResult(null);}} placeholder={"例如：\n第一章 数学分析\n1. 极限与连续\n2. 微分中值定理\n第二章 线性代数\n1. 矩阵与线性方程组"}/></label>
                <div className="syllabus-import-actions"><button className="quiet-button" onClick={importSyllabus} disabled={importingSyllabus || !syllabusText.trim()}>{importingSyllabus ? "正在归档与解析…" : "保存文本并解析"}</button><label className="pdf-import-control">选择 PDF 考纲<input type="file" accept="application/pdf,.pdf" disabled={importingSyllabus} onChange={(e)=>{const file=e.currentTarget.files?.[0];if(file) void importSyllabusPdf(file);e.currentTarget.value="";}}/></label>{syllabusResult && <button className="welcome-action" onClick={appendParsedSyllabus}>加入课程大纲</button>}</div>
                {syllabusResult && <div className="syllabus-preview">
                  <div className="syllabus-preview-meta"><strong>解析预览</strong><span>{syllabusResult.section_count} 个章节 · {syllabusResult.topic_count} 个条目</span></div>
                  {syllabusResult.sections.map((section,index)=><div className="parsed-section" key={index}><strong>{index+1}. {section.title}</strong><ul>{section.topics.map((topic,i)=><li key={i}>{topic}</li>)}</ul><small>来源行：{section.source_lines.join(", ")}</small></div>)}
                  <p className="source-path">提取文本：{syllabusResult.source}{syllabusResult.pdf_source ? " · PDF 原件：" + syllabusResult.pdf_source + " · " + syllabusResult.page_count + " 页" : ""}</p>
                </div>}
              </section>
              <div className="daily-heading"><div><div className="form-eyebrow">DAILY CURRICULUM</div><h3>逐日学习计划 <span>{course.days.length}</span></h3></div><button className="quiet-button" onClick={()=>setAddingDay((v)=>!v)}>{addingDay ? "收起" : "＋ 添加学习日"}</button></div>
              {addingDay && <form className="day-create-form" onSubmit={addDay}>
                <label>学习日标题<input required autoFocus value={dayDraft.title} onChange={(e)=>setDayDraft({...dayDraft,title:e.target.value})} placeholder="例如：Newton 插值多项式"/></label>
                <label>知识点<textarea rows={2} value={dayDraft.topics} onChange={(e)=>setDayDraft({...dayDraft,topics:e.target.value})} placeholder="今天要学习的定义、定理、方法…"/></label>
                <label>教材阅读<textarea rows={2} value={dayDraft.reading} onChange={(e)=>setDayDraft({...dayDraft,reading:e.target.value})} placeholder="书名、章节、页码和阅读目标…"/></label>
                <label>Assignment<textarea rows={3} value={dayDraft.assignment} onChange={(e)=>setDayDraft({...dayDraft,assignment:e.target.value})} placeholder="证明题、计算题、编程题或建模任务…"/></label>
                <button className="welcome-action" disabled={saving}>{saving ? "正在创建…" : "创建学习日"}</button>
              </form>}
              {course.days.length === 0 && <div className="academy-empty"><strong>课程大纲已经有位置了。</strong><p>添加第一个学习日，将知识点、教材阅读和作业放在同一个单元里。</p></div>}
              <div className="daily-list">{course.days.map((day)=>(
                <details className="daily-card" key={day.id}>
                  <summary><span className="day-number">{String(day.number).padStart(2,"0")}</span><span className="day-title">{day.title}</span><span className={"day-status status-"+day.status}>{dayStatusLabels[day.status]}</span></summary>
                  <div className="daily-fields">
                    <label>标题<input value={day.title} onChange={(e)=>updateDay(day.id,{title:e.target.value})}/></label>
                    <label>状态<select value={day.status} onChange={(e)=>updateDay(day.id,{status:e.target.value as DayStatus})}>{Object.entries(dayStatusLabels).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
                    <label className="wide-field">知识点<textarea rows={2} value={day.topics} onChange={(e)=>updateDay(day.id,{topics:e.target.value})}/></label>
                    <label className="wide-field">教材阅读<textarea rows={2} value={day.reading} onChange={(e)=>updateDay(day.id,{reading:e.target.value})}/></label>
                    <label className="wide-field">Assignment<textarea rows={3} value={day.assignment} onChange={(e)=>updateDay(day.id,{assignment:e.target.value})}/></label>
                    <label className="wide-field">个人学习记录<textarea rows={3} value={day.notes} onChange={(e)=>updateDay(day.id,{notes:e.target.value})}/></label>
                  </div>
                </details>
              ))}</div>
              <div className="academy-bottom-save"><span>每日单元会分别保存为独立 Markdown 文件，可在 Obsidian 中打开。</span><button className="welcome-action" onClick={saveCourse} disabled={saving}>{saving ? "保存中…" : "保存所有修改"}</button></div>
            </div>
          ) : (
            <div className="academy-empty large-empty">
              <div className="placeholder-icon">▤</div><h2>{courses.length ? "选择一门课程继续学习" : "建立你的第一门数学课程"}</h2>
              <p>{courses.length ? "从左侧课程列表打开项目，继续调整考纲、书目和每日学习计划。" : "把竞赛考纲、推荐书目和自己的学习目标放进一个长期可维护的课程项目。"}</p>
              <button className="welcome-action" onClick={()=>setCreating(true)}>＋ 新建学习项目</button>
            </div>
          )}
        </section>
      </div>
      <p className="academy-storage-note">LOCAL MARKDOWN STORAGE · .mathnb/academy/courses/ · AI syllabus generation is the next integration step.</p>
    </main>
  );
}


function Classroom({ onOpenNotebook, onOpenAcademy }: { onOpenNotebook: () => void; onOpenAcademy: () => void }) {
  const [courses, setCourses] = useState<Array<{id:string;title:string;kind:string;status:string;day_count:number}>>([]);
  const [courseId, setCourseId] = useState("");
  const [course, setCourse] = useState<AcademyCourse | null>(null);
  const [dayId, setDayId] = useState("");
  const [notes, setNotes] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    let alive = true;
    api<typeof courses>("academy/courses").then((rows) => {
      if (!alive) return;
      const activeRows = rows.filter((row) => row.status !== "archived");
      setCourses(activeRows);
      if (!courseId && activeRows.length) setCourseId(activeRows[0].id);
      setLoading(false);
    }).catch((e) => { if (alive) {setError(String(e));setLoading(false);} });
    return () => { alive = false; };
  }, []);

  useEffect(() => {
    if (!courseId) {setCourse(null);return;}
    let alive = true;
    api<AcademyCourse>("academy/course?id=" + encodeURIComponent(courseId)).then((data) => {
      if (!alive) return;
      setCourse(data);
      const nextDay = data.days.find((day) => day.status === "learning") || data.days.find((day) => day.status === "planned") || data.days[0];
      setDayId(nextDay?.id || "");
      setNotes(nextDay?.notes || "");
      setError("");
    }).catch((e) => {if (alive) setError(String(e));});
    return () => {alive = false;};
  }, [courseId]);

  const selectedDay = course?.days.find((day) => day.id === dayId) || null;
  useEffect(() => { setNotes(selectedDay?.notes || ""); }, [dayId, course?.id]);

  async function saveDay(patch: Partial<AcademyDay>) {
    if (!course || !selectedDay) return;
    const updatedDays = course.days.map((day) => day.id === selectedDay.id ? {...day,...patch} : day);
    setSaving(true);setError("");setMessage("");
    try {
      const saved = await api<AcademyCourse>("academy/course", {id:course.id,days:updatedDays});
      setCourse(saved);
      const savedDay = saved.days.find((day)=>day.id===selectedDay.id);
      setNotes(savedDay?.notes || "");
      setMessage("学习记录已保存到本地 Markdown。");
    } catch(e) {setError(String(e));}
    finally {setSaving(false);}
  }

  return (
    <main className="classroom-page">
      <div className="academy-heading">
        <div><div className="eyebrow">TODAY · FOCUS · REFLECT</div><h1>每日课堂</h1><p>把当天的知识点、教材阅读、作业和学习记录放在一个连续的学习界面。</p></div>
        <button className="quiet-button" onClick={onOpenNotebook}>打开数学笔记本 ↗</button>
      </div>
      {error && <div className="academy-alert" role="alert">{error}</div>}
      {message && <div className="academy-message" role="status">{message}</div>}
      {loading ? <div className="academy-empty">正在读取课程…</div> : courses.length === 0 ? (
        <div className="academy-empty large-empty"><div className="placeholder-icon">◫</div><h2>先建立一门课程</h2><p>每日课堂会读取课程学院中的逐日学习计划。</p><button className="welcome-action" onClick={onOpenAcademy}>前往课程学院</button></div>
      ) : (
        <div className="classroom-layout">
          <aside className="classroom-course-select">
            <label>当前课程<select value={courseId} onChange={(e)=>setCourseId(e.target.value)}>{courses.map((item)=><option key={item.id} value={item.id}>{item.title}</option>)}</select></label>
            <div className="classroom-day-list"><div className="course-rail-heading"><strong>DAILY PLAN</strong><span>{course?.days.length || 0}</span></div>
              {course?.days.map((day)=><button key={day.id} className={"classroom-day-item "+(dayId===day.id?"selected":"")} onClick={()=>setDayId(day.id)}><span className="day-number">{String(day.number).padStart(2,"0")}</span><span><strong>{day.title}</strong><small>{dayStatusLabels[day.status]}</small></span></button>)}
              {course && course.days.length===0 && <p className="academy-muted">这门课程还没有学习日，请先在课程学院中添加。</p>}
            </div>
          </aside>
          <section className="classroom-content">
            {!course || !selectedDay ? <div className="academy-empty large-empty"><h2>还没有可学习的单元</h2><p>先在课程学院添加 Day 001。</p></div> : <>
              <div className="classroom-title-row"><div><div className="form-eyebrow">{course.title.toUpperCase()} · DAY {String(selectedDay.number).padStart(3,"0")}</div><h2>{selectedDay.title}</h2></div><span className={"day-status status-"+selectedDay.status}>{dayStatusLabels[selectedDay.status]}</span></div>
              <section className="classroom-section"><div className="classroom-section-label">01 · LEARNING OBJECTIVES</div><h3>今天要学什么</h3><p>{selectedDay.topics || "尚未填写知识点。请在课程学院中补充今天的学习目标。"}</p></section>
              <section className="classroom-section"><div className="classroom-section-label">02 · READING</div><h3>教材阅读</h3><p>{selectedDay.reading || "尚未指定教材章节与页码。"}</p></section>
              <section className="classroom-section"><div className="classroom-section-label">03 · ASSIGNMENT</div><h3>今日作业</h3><div className="assignment-copy">{selectedDay.assignment || "尚未布置作业。"}</div><button className="quiet-button" onClick={onOpenNotebook}>打开数学笔记本完成作业 →</button></section>
              <section className="classroom-section classroom-notes"><div className="classroom-section-label">04 · LEARNING JOURNAL</div><h3>我的学习记录</h3><textarea rows={8} value={notes} onChange={(e)=>setNotes(e.target.value)} placeholder="记录今天理解的定义、证明思路、卡住的问题，以及需要向 AI 提问的内容…"/><div className="classroom-actions"><button className="quiet-button" onClick={()=>saveDay({notes})} disabled={saving}>{saving?"保存中…":"保存学习记录"}</button><button className="welcome-action" onClick={()=>saveDay({notes,status:"completed"})} disabled={saving}>{saving?"保存中…":"标记今天已完成"}</button></div></section>
            </>}
          </section>
        </div>
      )}
    </main>
  );
}


type WorkMode = "assist" | "reading" | "project";
function StudyWorkbench({ onOpenAcademy, onOpenNotebook }: { onOpenAcademy: () => void; onOpenNotebook: () => void }) {
  const [courses, setCourses] = useState<Array<{id:string;title:string;status:string}>>([]);
  const [courseId, setCourseId] = useState("");
  const [course, setCourse] = useState<AcademyCourse | null>(null);
  const [dayId, setDayId] = useState("");
  const [project, setProject] = useState<Project | null>(null);
  const [note, setNote] = useState("");
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [mode, setMode] = useState<WorkMode>("assist");
  const [noteView, setNoteView] = useState<"edit" | "preview">("edit");
  const [readerOpen, setReaderOpen] = useState(false);
  const [question, setQuestion] = useState("");
  const [selectedText, setSelectedText] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [login, setLogin] = useState(false);
  const [token, setToken] = useState("");
  const readerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let alive = true;
    api<{authenticated:boolean}>("status").then(async(status)=>{
      if(!alive)return;
      if(!status.authenticated){setLogin(true);setLoading(false);return;}
      const [rows,doc]=await Promise.all([
        api<Array<{id:string;title:string;status:string}>>("academy/courses"),
        api<Project>("document"),
      ]);
      if(!alive)return;
      setCourses(rows.filter((row)=>row.status!=="archived"));
      const firstCourse=rows.find((row)=>row.status==="active")||rows.find((row)=>row.status!=="archived");
      if(firstCourse)setCourseId(firstCourse.id);
      setProject(doc);
      const textBlock = doc.blocks.find((block)=>block.type==="text"&&block.kind==="study-note");
      setNote(textBlock?.body || "");
      setLoading(false);
    }).catch((e)=>{if(alive){setError(String(e));setLoading(false);}});
    return ()=>{alive=false;};
  }, []);

  useEffect(()=>{
    if(!courseId){setCourse(null);setDayId("");return;}
    let alive=true;
    api<AcademyCourse>("academy/course?id="+encodeURIComponent(courseId))
      .then((data)=>{
        if(!alive)return;
        setCourse(data);
        const target=data.days.find((day)=>day.status==="learning")||data.days.find((day)=>day.status==="planned")||data.days[0];
        setDayId(target?.id||"");
        setError("");
      }).catch((e)=>{if(alive)setError(String(e));});
    return ()=>{alive=false;};
  },[courseId]);

  const day=course?.days.find((item)=>item.id===dayId)||null;
  const inkKind = day ? `study-workbench:${day.id}` : "study-workbench";
  const inkBlock=project?.blocks.find((block)=>block.type==="ink"&&block.kind===inkKind)
    || (day && course?.days[0]?.id===day.id
      ? project?.blocks.find((block)=>block.type==="ink"&&block.kind==="study-workbench")
      : null)
    || null;
  const readerBlock=project?.blocks.find((block)=>block.type==="reference"&&block.ref)||null;
  const inkValue=inkBlock&&project
    ? ((project.assets[inkBlock.id] as Ink | undefined) || {schema:"mathnb.ink",version:1,id:inkBlock.id,unit:"doc",strokes:[]})
    : null;

  async function saveNotebook() {
    if(!project)return;
    setSaving(true);setError("");setMessage("");
    try {
      const blocks=[...project.blocks];
      const index=blocks.findIndex((block)=>block.type==="text"&&block.kind==="study-note");
      if(index>=0) blocks[index]={...blocks[index],body:note};
      else blocks.unshift({...newBlock("text"),kind:"study-note",title:"学习工作台笔记",body:note});
      const saved=await api<Project>("document",{...project,blocks});
      setProject(saved);setDirty(false);setNote(saved.blocks.find((block)=>block.type==="text"&&block.kind==="study-note")?.body||"");
      setMessage("笔记与手写内容已保存到当前 Markdown 项目。");
    }catch(e){setError(String(e));}
    finally{setSaving(false);}
  }

  function updateInk(value:Ink) {
    if(!project||!inkBlock)return;
    setProject({...project,assets:{...project.assets,[inkBlock.id]:value}});
    setDirty(true);
  }

  function addHandwriting() {
    if(!project)return;
    if(!day)return;
    const block={...newBlock("ink"),kind:`study-workbench:${day.id}`,title:`Day ${String(day.number).padStart(3,"0")} 手写作业`};
    const asset:Ink={schema:"mathnb.ink",version:1,id:block.id,unit:"doc",strokes:[]};
    setProject({...project,blocks:[...project.blocks,block],assets:{...project.assets,[block.id]:asset}});
    setDirty(true);
  }

  function updateReader(block:Block) {
    if(!project)return;
    setProject({...project,blocks:project.blocks.map((item)=>item.id===block.id?block:item)});
    setDirty(true);
  }

  function openReading() {
    setMode("reading");
    setReaderOpen(true);
    window.setTimeout(()=>readerRef.current?.scrollIntoView({behavior:"smooth",block:"start"}),80);
  }

  if(login) return (
    <main className="login">
      <h1>Math Notebook</h1>
      <form onSubmit={async(e)=>{e.preventDefault();try{await api("login",{token});setToken("");window.location.reload();}catch(err){setError(String(err));}}}>
        <label>访问口令<input aria-label="访问口令" type="password" value={token} onChange={(e)=>setToken(e.target.value)} autoFocus /></label>
        <button className="primary" disabled={!token}>进入学习工作台</button>
        {error&&<p role="alert" className="error">{error}</p>}
      </form>
    </main>
  );

  return (
    <main className="study-workbench">
      <div className="study-workbench-head">
        <div className="study-title">
          <div className="eyebrow">A CONTINUOUS MATHEMATICAL LEARNING SPACE</div>
          <h1>学习工作台</h1>
          <p>阅读、思考、书写与讨论，在同一个学习现场完成。</p>
        </div>
        <div className="study-mode-switch" role="tablist" aria-label="工作模式">
          <button role="tab" aria-selected={mode==="assist"} className={mode==="assist"?"selected":""} onClick={()=>setMode("assist")}>✳ AI 辅助学习</button>
          <button role="tab" aria-selected={mode==="reading"} className={mode==="reading"?"selected":""} onClick={openReading}>▤ 教材阅读</button>
          <button role="tab" aria-selected={mode==="project"} className={mode==="project"?"selected":""} onClick={()=>{setMode("project");onOpenAcademy();}}>⌘ 项目模式</button>
        </div>
      </div>

      {error&&<div className="academy-alert" role="alert">{error}</div>}
      {message&&<div className="academy-message" role="status">{message}</div>}

      <div className="study-grid">
        <section className="study-panel note-panel">
          <div className="study-panel-heading">
            <div><div className="study-kicker">01 / NOTEBOOK</div><h2>数学笔记</h2></div>
            <span className={dirty?"study-unsaved":"study-saved"}>{dirty?"未保存":"本地文档"}</span>
          </div>
          <div className="note-tools">
            <div className="note-format-tags"><span>Markdown</span><span>LaTeX</span></div>
            <div className="note-view-switch" role="group" aria-label="笔记视图">
              <button aria-pressed={noteView==="edit"} className={noteView==="edit"?"active":""} onClick={()=>setNoteView("edit")}>编辑</button>
              <button aria-pressed={noteView==="preview"} className={noteView==="preview"?"active":""} onClick={()=>setNoteView("preview")}>预览</button>
            </div>
            <button className="note-full-editor" onClick={onOpenNotebook}>完整编辑器 ↗</button>
          </div>
          {noteView==="edit" ? <>
            <label className="study-note-label" htmlFor="study-note-editor">Markdown / LaTeX 源码</label>
            <textarea id="study-note-editor" className="study-note-editor" value={note} onChange={(e)=>{setNote(e.target.value);setDirty(true);}} placeholder={"# 今日笔记\n\n在这里记录定义、定理、推导与证明……\n\n例如：\n$\nf(x)=\\int_a^b f(x)\\,dx\n$"} />
            <div className="note-editor-hint">支持 GFM、行内公式 $...$ 与独立公式 $...$</div>
          </> : <>
            <div className="study-preview-heading"><span>RENDERED NOTE</span><span>KaTeX · GFM</span></div>
            <div className="study-note-preview prose note-preview-expanded">
              {note.trim()?<Markdown remarkPlugins={[remarkGfm,remarkMath]} rehypePlugins={[rehypeKatex]}>{note}</Markdown>:<p className="study-placeholder">还没有笔记内容。切换到编辑视图开始记录。</p>}
            </div>
          </>}
          <div className="study-note-footer">
            <span>保存至当前项目 Markdown 文档</span>
            <button className="welcome-action" onClick={()=>void saveNotebook()} disabled={!dirty||saving}>{saving?"保存中…":"保存笔记"}</button>
          </div>
        </section>

        <section className="study-panel lesson-panel">
          <div className="study-panel-heading">
            <div><div className="study-kicker">02 / TODAY'S STUDY</div><h2>今日学习</h2></div>
            <span className="study-date">{new Date().toLocaleDateString("zh-CN",{year:"numeric",month:"2-digit",day:"2-digit"})}</span>
          </div>
          {loading?<p className="study-placeholder">正在读取课程与文档…</p>:<>
            <label className="study-course-select">当前学习项目
              <select value={courseId} onChange={(e)=>setCourseId(e.target.value)}>
                <option value="">选择课程项目</option>
                {courses.map((item)=><option key={item.id} value={item.id}>{item.title}</option>)}
              </select>
            </label>
            {course&&<>
              <div className="study-progress-card">
                <div className="study-progress-meta"><span>{course.title}</span><strong>{course.days.filter((item)=>item.status==="completed").length} / {course.days.length} DAYS</strong></div>
                <div className="study-progress-track"><i style={{width:(course.days.length?course.days.filter((item)=>item.status==="completed").length/course.days.length*100:0)+"%"}}/></div>
                <div className="study-day-select"><label>学习日<select value={dayId} onChange={(e)=>setDayId(e.target.value)}>{course.days.map((item)=><option key={item.id} value={item.id}>Day {String(item.number).padStart(3,"0")} · {item.title}</option>)}</select></label></div>
              </div>
              {day?<div className="study-assignment">
                <div className="study-day-heading"><span>DAY {String(day.number).padStart(3,"0")}</span><span className={"day-status status-"+day.status}>{dayStatusLabels[day.status]}</span></div>
                <h3>{day.title}</h3>
                <div className="study-task-block"><strong>今日知识点</strong><p>{day.topics||"课程学院尚未填写今日知识点。"}</p></div>
                <div className="study-task-block"><strong>教材阅读</strong><p>{day.reading||"尚未指定教材章节与页码。"}</p></div>
                <div className="study-task-block assignment-task"><strong>ASSIGNMENT</strong><p>{day.assignment||"尚未布置作业。"}</p></div>
                <div className="study-handwriting">
                  <div className="study-handwriting-head"><strong>手写作业区</strong><span>触控笔 / 鼠标 / 触控板</span></div>
                  {inkValue?<InkEditor value={inkValue} onChange={updateInk}/>:<div className="study-handwriting-empty"><span>✎</span><p>为 Day {String(day.number).padStart(3,"0")} 创建独立手写页，笔迹不会与其他学习日混在一起。</p><button onClick={addHandwriting}>＋ 创建本日手写页</button></div>}
                </div>
                <button className="study-complete-button" onClick={async()=>{
                  if(!course)return;
                  const days=course.days.map((item)=>item.id===day.id?{...item,status:"completed" as DayStatus}:item);
                  try{const saved=await api<AcademyCourse>("academy/course",{...course,days});setCourse(saved);setMessage("已将今天标记为完成。");}
                  catch(e){setError(String(e));}
                }}>标记今日学习完成</button>
              </div>:<div className="study-empty">这门课程还没有逐日学习计划。<button onClick={onOpenAcademy}>前往课程学院添加 →</button></div>}
            </>}
            {!course&&<div className="study-empty">选择一门课程，今日知识点、阅读任务和作业会显示在这里。<button onClick={onOpenAcademy}>建立 / 管理课程 →</button></div>}
          </>}
        </section>

        <section className="study-panel assistant-panel">
          <div className="study-panel-heading">
            <div><div className="study-kicker">03 / AI TUTOR</div><h2>AI 助教</h2></div>
            <span className="assistant-status"><i/>待接入</span>
          </div>
          <div className="assistant-context">
            <span>当前上下文</span>
            <strong>{course?.title||"尚未选择课程"}</strong>
            <small>{day?("Day "+day.number+" · "+day.title):"选择课程后可建立学习上下文"}</small>
            {selectedText&&<blockquote className="assistant-selection">教材选区：{selectedText}</blockquote>}
          </div>
          <div className="assistant-conversation">
            <div className="assistant-welcome-mark">∑</div>
            <h3>让问题从这里开始</h3>
            <p>未来的助教会结合当前课程、今日知识点、笔记和教材选区回答，而不是只进行无上下文的聊天。</p>
            <div className="assistant-capabilities">
              <span>概念解释</span><span>证明推导</span><span>作业讨论</span><span>错因分析</span>
            </div>
          </div>
          <div className="assistant-compose">
            <textarea rows={3} value={question} onChange={(e)=>setQuestion(e.target.value)} placeholder="写下你在学习中遇到的问题……"/>
            <div><small>AI 服务尚未配置；此处暂不发送或模拟回答。</small><button disabled title="AI 接口尚未接入">发送 ↗</button></div>
          </div>
          <div className={"study-reader "+(readerOpen?"is-open":"")} ref={readerRef}>
            <div className="study-reader-heading">
              <div><div className="study-kicker">04 / TEXTBOOK LINK</div><strong>教材联动 · 划词阅读</strong></div>
              <div className="study-reader-actions">
                <button aria-expanded={readerOpen} onClick={()=>setReaderOpen((value)=>!value)}>{readerOpen?"收起教材":"展开教材"}</button>
                <button onClick={onOpenNotebook}>管理教材 ↗</button>
              </div>
            </div>
            {readerOpen&&<>
              {readerBlock&&project?<Reader block={readerBlock} onChange={updateReader} onQuoteSelected={setSelectedText}/>:<div className="study-reader-empty"><p>当前文档还没有关联 PDF / EPUB 教材。</p><button onClick={onOpenNotebook}>在数学笔记中添加教材引用</button></div>}
              <p className="study-reader-note">支持 PDF / EPUB 阅读、页码或章节位置保存和摘录；AI 划词讲解尚未接入。</p>
            </>}
          </div>
        </section>
      </div>
      <div className="study-workbench-foot"><span>LOCAL-FIRST · MARKDOWN · ORIGINAL INK ASSETS</span><span>笔记与手写数据保存在本地项目中</span></div>
    </main>
  );
}

type SectionId = "home" | "workbench" | "academy" | "classroom" | "notebook" | "laboratory" | "library" | "review" | "journal";
const sections: { id: SectionId; label: string; en: string; icon: string }[] = [
  { id: "home", label: "学习首页", en: "Overview", icon: "⌂" },
  { id: "workbench", label: "学习工作台", en: "Workbench", icon: "▦" },
  { id: "academy", label: "课程学院", en: "Academy", icon: "▤" },
  { id: "classroom", label: "每日课堂", en: "Classroom", icon: "◫" },
  { id: "notebook", label: "数学笔记", en: "Notebook", icon: "✎" },
  { id: "laboratory", label: "计算实验室", en: "Laboratory", icon: "⌘" },
  { id: "library", label: "教材与文献", en: "Library", icon: "▥" },
  { id: "review", label: "作业与复习", en: "Review", icon: "✓" },
  { id: "journal", label: "数学周报", en: "Math Journal", icon: "▧" },
];

function App() {
  const [active, setActive] = useState<SectionId>("workbench");
  const [summary, setSummary] = useState<{ blocks: number; code: number; ink: number; references: number } | null>(null);
  const [summaryError, setSummaryError] = useState("");
  useEffect(() => {
    let alive = true;
    api<Project>("document").then((data) => {
      if (!alive) return;
      setSummary({
        blocks: data.blocks.length,
        code: data.blocks.filter((b) => b.type === "code").length,
        ink: data.blocks.filter((b) => b.type === "ink").length,
        references: data.blocks.filter((b) => b.type === "reference").length,
      });
    }).catch((error) => { if (alive) setSummaryError(String(error)); });
    return () => { alive = false; };
  }, [active]);
  const activeSection = sections.find((item) => item.id === active) || sections[0];
  return (
    <div className="app-shell">
      <aside className="app-sidebar">
        <div className="brand-lockup">
          <div className="brand-mark">M</div>
          <div><div className="brand-name">MATH NOTEBOOK</div><div className="brand-caption">PERSONAL WORKBENCH</div></div>
        </div>
        <div className="sidebar-label">WORKSPACE</div>
        <nav className="side-nav" aria-label="主导航">
          {sections.map((item) => (
            <button key={item.id} className={"nav-item " + (active === item.id ? "active" : "")}
              aria-current={active === item.id ? "page" : undefined} onClick={() => setActive(item.id)}>
              <span className="nav-icon" aria-hidden="true">{item.icon}</span>
              <span className="nav-copy"><span>{item.label}</span><small>{item.en}</small></span>
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="local-status"><span className="status-dot" /> LOCAL-FIRST</div>
          <p>学习成果保存在启动时指定的本地项目目录中。</p>
        </div>
      </aside>
      <div className="app-main">
        <div className="app-topbar">
          <div className="breadcrumb">MATH NOTEBOOK <span>/</span> {activeSection.en.toUpperCase()}</div>
          <div className="topbar-meta">
            <span className="local-pill"><span className="status-dot" /> 本机工作区</span>
            <span className="topbar-divider" />
            <span className="topbar-date">MATHEMATICS · LEARNING · RESEARCH</span>
          </div>
        </div>
        {active === "notebook" ? <DocumentEditor /> : active === "academy" ? <Academy /> : active === "classroom" ? <Classroom onOpenNotebook={() => setActive("notebook")} onOpenAcademy={() => setActive("academy")} /> : active === "workbench" ? <StudyWorkbench onOpenNotebook={() => setActive("notebook")} onOpenAcademy={() => setActive("academy")} /> : active === "home" ? (
          <main className="dashboard-page">
            <section className="welcome-panel">
              <div>
                <div className="eyebrow">YOUR MATHEMATICAL WORKSPACE</div>
                <h1>让每一次学习，<em>都留下痕迹。</em></h1>
                <p>从课程规划、教材阅读，到手写推导与数值实验，逐步建立属于自己的数学知识库。</p>
                <button className="welcome-action" onClick={() => setActive("workbench")}>进入综合学习工作台 <span>→</span></button>
              </div>
              <div className="welcome-geometry" aria-hidden="true">
                <div className="geometry-ring ring-one" /><div className="geometry-ring ring-two" />
                <div className="geometry-axis axis-x" /><div className="geometry-axis axis-y" />
                <span className="geometry-point point-a" /><span className="geometry-point point-b" />
                <span className="geometry-formula">f(x) = ∫ φ(t) dt</span>
              </div>
            </section>
            <div className="section-heading">
              <div><div className="eyebrow">START HERE</div><h2>学习工作台</h2></div>
              <span className="section-note">从一个入口，完成一整段学习循环</span>
            </div>
            <section className="dashboard-grid">
              <button className="dashboard-card featured-card" onClick={() => setActive("academy")}>
                <span className="card-index">01 / PLAN</span><span className="card-symbol">▤</span>
                <strong>课程学院</strong><span className="card-description">从考纲和推荐书目建立逐日课程计划。</span><span className="card-link">规划一门课程 →</span>
              </button>
              <button className="dashboard-card" onClick={() => setActive("notebook")}>
                <span className="card-index">02 / WRITE</span><span className="card-symbol">✎</span>
                <strong>数学笔记</strong><span className="card-description">在同一份数学文档中组织文字、公式、手写和代码。</span><span className="card-link">打开现有编辑器 →</span>
              </button>
              <button className="dashboard-card" onClick={() => setActive("laboratory")}>
                <span className="card-index">03 / COMPUTE</span><span className="card-symbol">⌘</span>
                <strong>计算实验室</strong><span className="card-description">把数学模型转化为 Python 程序与数值实验。</span><span className="card-link">查看计算工作流 →</span>
              </button>
              <button className="dashboard-card" onClick={() => setActive("library")}>
                <span className="card-index">04 / READ</span><span className="card-symbol">▥</span>
                <strong>教材与文献</strong><span className="card-description">管理教材、论文、阅读位置与数学术语。</span><span className="card-link">进入个人书库 →</span>
              </button>
              <button className="dashboard-card" onClick={() => setActive("review")}>
                <span className="card-index">05 / REVIEW</span><span className="card-symbol">✓</span>
                <strong>作业与复习</strong><span className="card-description">集中查看提交、批改反馈和需要复习的知识点。</span><span className="card-link">查看复习系统 →</span>
              </button>
              <button className="dashboard-card" onClick={() => setActive("journal")}>
                <span className="card-index">06 / DISCOVER</span><span className="card-symbol">▧</span>
                <strong>数学周报</strong><span className="card-description">持续阅读数学研究进展，积累长期研究兴趣。</span><span className="card-link">查看期刊规划 →</span>
              </button>
            </section>
            <div className="section-heading lower-heading">
              <div><div className="eyebrow">CURRENT PROJECT</div><h2>当前文档概况</h2></div>
              <span className="section-note">来自当前启动的本地项目</span>
            </div>
            <section className="project-summary">
              {summary ? <>
                <div className="summary-intro"><span className="summary-file">MD</span><div><strong>当前数学文档</strong><small>本地项目 · Markdown 与原始资产</small></div></div>
                <div className="summary-stat"><strong>{summary.blocks}</strong><small>内容块</small></div>
                <div className="summary-stat"><strong>{summary.ink}</strong><small>手写块</small></div>
                <div className="summary-stat"><strong>{summary.code}</strong><small>Python 块</small></div>
                <div className="summary-stat"><strong>{summary.references}</strong><small>教材引用</small></div>
                <button className="summary-open" onClick={() => setActive("notebook")}>打开文档 →</button>
              </> : <div className="summary-empty">{summaryError ? "当前文档尚未连接或需要登录。进入数学笔记即可打开现有工作台。" : "正在读取当前本地项目…"}</div>}
            </section>
            <p className="dashboard-footnote">综合学习工作台已整合课程日程、Markdown/LaTeX 笔记、手写画布与 PDF/EPUB 阅读。AI 模型对话、教材 AI 导读和自动批改仍待接入。</p>
          </main>
        ) : (
          <main className="module-placeholder">
            <div className="eyebrow">WORK IN PROGRESS · PHASED DEVELOPMENT</div>
            <div className="placeholder-icon">{activeSection.icon}</div>
            <h1>{activeSection.label}</h1><p className="placeholder-en">{activeSection.en}</p>
            <p className="placeholder-description">这个分区已经进入整体工作台的信息架构，但功能尚未接入。我们会按照产品策划案逐步实现，并继续复用现有的本地 Markdown、手写、阅读器与计算引擎。</p>
            <div className="placeholder-boundary"><strong>当前可用能力</strong><span>现有数学文档编辑器 · Markdown / LaTeX · 手写 · 图形 · PDF/EPUB 引用 · 按需 Python</span></div>
            <button className="welcome-action" onClick={() => setActive("notebook")}>先使用现有文档工作台 <span>→</span></button>
          </main>
        )}
      </div>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
