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

type SectionId = "home" | "academy" | "classroom" | "notebook" | "laboratory" | "library" | "review" | "journal";
const sections: { id: SectionId; label: string; en: string; icon: string }[] = [
  { id: "home", label: "学习首页", en: "Overview", icon: "⌂" },
  { id: "academy", label: "课程学院", en: "Academy", icon: "▤" },
  { id: "classroom", label: "每日课堂", en: "Classroom", icon: "◫" },
  { id: "notebook", label: "数学笔记", en: "Notebook", icon: "✎" },
  { id: "laboratory", label: "计算实验室", en: "Laboratory", icon: "⌘" },
  { id: "library", label: "教材与文献", en: "Library", icon: "▥" },
  { id: "review", label: "作业与复习", en: "Review", icon: "✓" },
  { id: "journal", label: "数学周报", en: "Math Journal", icon: "▧" },
];

function App() {
  const [active, setActive] = useState<SectionId>("home");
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
        {active === "notebook" ? <DocumentEditor /> : active === "home" ? (
          <main className="dashboard-page">
            <section className="welcome-panel">
              <div>
                <div className="eyebrow">YOUR MATHEMATICAL WORKSPACE</div>
                <h1>让每一次学习，<em>都留下痕迹。</em></h1>
                <p>从课程规划、教材阅读，到手写推导与数值实验，逐步建立属于自己的数学知识库。</p>
                <button className="welcome-action" onClick={() => setActive("notebook")}>继续进入文档工作台 <span>→</span></button>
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
            <p className="dashboard-footnote">当前版本先建立统一导航与首页。课程管理、独立笔记本、教材 AI 导读和作业批改将在后续阶段逐项接入；此处不会用静态演示冒充已实现功能。</p>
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
