import React, { useCallback, useEffect, useMemo, useState } from "react";

const STAGES = [
  { id: "迁程眉", hint: "开程与客机入档" },
  { id: "客机档", hint: "源侧客机名册" },
  { id: "预拷流水", hint: "首轮页流入轨" },
  { id: "脏页环", hint: "迭代追赶到收敛" },
  { id: "切轨窗", hint: "短窗停机切轨" },
  { id: "认领席", hint: "对端起卷认领" },
  { id: "页差帘", hint: "源对端页账" },
  { id: "迁成核", hint: "四位同票核对" },
  { id: "拒迁证", hint: "跨架拒证与架别对" },
  { id: "宿机表", hint: "宿号对架别" },
];

const 宿选项 = ["宿甲", "宿乙", "宿丙"];

async function api(path, opts) {
  const r = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  return r.json();
}

function say(path, r) {
  if (!r) return { text: "无应答", bad: true };
  if (path === "/开迁程" && r.ok === false) {
    const 证 = r.拒迁证号 || r.证号;
    return {
      text: `红灯 · ${r.源架 || "?"} → ${r.目标架 || "?"} · 拒迁证 ${证 || "缺失"} · ${r.err || ""}`,
      bad: true,
    };
  }
  if (r.ok === false && r.err) return { text: r.err, bad: true };
  if (path === "/迁面卸净") return { text: `迁面已卸净 · 世代 ${r.迁面世代 ?? "—"}` };
  if (path === "/纳入客机") return { text: r.msg || `已纳入客机 ${r.纳入 ?? ""}`.trim() };
  if (path === "/开迁程") {
    return { text: `绿 · ${r.源架} → ${r.目标架} · 迁程 ${r.程号} 已开 · 预拷 ${r.流水号}` };
  }
  if (path === "/追赶一轮") {
    return {
      text: `第 ${r.迭代} 轮 · 脏页 ${r.脏页数} · ${r.收敛 === "是" ? "已收敛" : "未收敛"}`,
    };
  }
  if (path === "/开窗切轨") return { text: `切轨窗 ${r.窗号} 已合 · 停机 ${r.停机毫秒} ms` };
  if (path === "/对端认领起卷") {
    const pass = r.迁成核?.通过;
    return {
      text: `认领 ${r.席号} · 卷 ${r.对端卷号} · 估架 ${r.页差?.估架 ?? "—"} · ${pass ? "迁成核通过" : "迁成核未齐"}`,
      bad: !pass,
    };
  }
  if (path === "/零一主链") {
    const pass = r.迁成核?.通过;
    return {
      text: pass ? `主链跑通 · 程 ${r.迁成核?.程号 || r.开迁?.程号 || ""}` : (r.err || "主链未齐"),
      bad: !pass,
    };
  }
  if (path === "/造半写") {
    return { text: `已造半截 · 程 ${r.程号} · 流 ${r.流水号} · ${r.源架} → ${r.目标架}`, bad: true };
  }
  if (path === "/清半写") {
    const n = r.清?.length ?? 0;
    return {
      text: n ? `首轮撤除 · 清 ${n} 条半写 · 轮次归零` : "无半写可清",
      bad: false,
    };
  }
  if (path === "/撕拒迁证") return { text: r.ok ? `拒迁证 ${r.撕} 已撕` : "无此证", bad: !r.ok };
  if (path === "/置宿架") return { text: `${r.宿号} 架别改为 ${r.架别}` };
  return { text: "已完成", bad: false };
}

function Sheet({ rows, cols, empty = "这一站还没有行" }) {
  if (!rows?.length) return <p className="empty">{empty}</p>;
  return (
    <div className="sheet">
      <table>
        <thead>
          <tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>{cols.map((c) => <td key={c}>{String(row[c] ?? "")}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function 架别({ 源架, 目标架, 一致, 徽 }) {
  const bad = !一致 || 徽 === "跨架";
  return (
    <span className={`arch ${bad ? "bad" : "ok"}`}>
      {源架 || "未知"} → {目标架 || "未知"}
      {徽 ? ` · ${徽}` : ""}
    </span>
  );
}

export default function App() {
  const [stage, setStage] = useState("迁程眉");
  const [data, setData] = useState(null);
  const [flash, setFlash] = useState({ text: "", bad: false });
  const [源宿, set源宿] = useState("宿甲");
  const [对端宿, set对端宿] = useState("宿乙");
  const [机号, set机号] = useState("机甲");

  const load = useCallback(async () => {
    setData(await api("/总览"));
  }, []);

  useEffect(() => { load(); }, [load]);

  const act = async (path, body) => {
    const r = await api(path, {
      method: "POST",
      body: body ? JSON.stringify(body) : undefined,
    });
    setFlash(say(path, r));
    await load();
    return r;
  };

  const 核 = data?.迁成核;
  const 架位 = 核?.架构位;
  const 审计 = data?.审计;

  const panel = useMemo(() => {
    if (!data) return <p className="empty">加载中…</p>;
    if (stage === "迁程眉") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/迁面卸净")}>迁面卸净</button>
            <button onClick={() => act("/纳入客机")}>纳入客机</button>
            <button onClick={() => act("/零一主链")}>一键主链（同架）</button>
          </div>
          <div className="ops route">
            <select value={机号} onChange={(e) => set机号(e.target.value)}>
              {(data.客机 || []).map((g) => <option key={g.机号}>{g.机号}</option>)}
              {!data.客机?.length && <option>机甲</option>}
            </select>
            <span className="arrow">源</span>
            <select value={源宿} onChange={(e) => set源宿(e.target.value)}>
              {宿选项.map((s) => <option key={s}>{s}</option>)}
            </select>
            <span className="arrow">→ 目标</span>
            <select value={对端宿} onChange={(e) => set对端宿(e.target.value)}>
              {宿选项.map((s) => <option key={s}>{s}</option>)}
            </select>
            <button className="primary" onClick={() => act("/开迁程", { 机号, 源宿, 对端宿 })}>
              开迁程
            </button>
          </div>
          <div className="arch-note">
            宿甲 x86_64 · 宿乙 aarch64 · 宿丙 x86_64。异架即红灯，落拒迁证，不落首轮。
          </div>
          <Sheet
            rows={data.迁程}
            cols={["程号", "机号", "源宿", "对端宿", "源架", "目标架", "跨架徽", "世代", "态"]}
          />
        </>
      );
    }
    if (stage === "客机档") {
      return (
        <>
          <Sheet rows={data.客机} cols={["机号", "名文", "内存页估", "架列", "态"]} />
          <div className="ops" style={{ marginTop: 16 }}>
            <button onClick={() => act("/置客架", { 机号: "机甲", 架列: "x86_64" })}>
              机甲架列 x86_64
            </button>
            <button onClick={() => act("/置客架", { 机号: "机乙", 架列: "aarch64" })}>
              机乙架列 aarch64
            </button>
          </div>
        </>
      );
    }
    if (stage === "预拷流水") {
      return (
        <>
          <div className="ops">
            <button className="danger" onClick={() => act("/造半写", { 机号, 源宿: "宿甲", 对端宿: "宿乙" })}>
              造异架半截
            </button>
            <button className="primary" onClick={() => act("/清半写", {})}>
              清半写 / 轮次归零
            </button>
          </div>
          <Sheet rows={data.预拷} cols={["流水号", "程号", "轮次", "页数", "字节估", "源架", "目标架", "半写"]} />
        </>
      );
    }
    if (stage === "脏页环") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/追赶一轮", {})}>追赶一轮</button>
          </div>
          <Sheet rows={data.脏页} cols={["环号", "程号", "迭代", "脏页数", "收敛"]} />
        </>
      );
    }
    if (stage === "切轨窗") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/开窗切轨", {})}>开窗切轨</button>
          </div>
          <Sheet rows={data.切轨} cols={["窗号", "程号", "停机毫秒", "态"]} />
        </>
      );
    }
    if (stage === "认领席") {
      return (
        <>
          <div className="ops">
            <button className="primary" onClick={() => act("/对端认领起卷", {})}>对端认领起卷</button>
          </div>
          <Sheet rows={data.认领} cols={["席号", "程号", "对端卷号", "态"]} />
        </>
      );
    }
    if (stage === "页差帘") {
      return (
        <Sheet
          rows={data.页差}
          cols={["帘号", "程号", "源页账", "对端页账", "差数", "源架", "目标架", "跨架", "估架", "字节估"]}
          empty="还没有页差帘；异架按目标架估字节，跨架记 1"
        />
      );
    }
    if (stage === "迁成核") {
      return (
        <>
          <p className={`verdict ${核?.通过 ? "pass" : "fail"}`}>
            {核?.通过 ? "核对通过" : `未通过 · ${核?.原因 || "迁程未齐"}`}
          </p>
          <div className="meter">
            {[
              ["预拷已入", 核?.预拷已入],
              ["追赶收敛", 核?.追赶收敛],
              ["切轨已合", 核?.切轨已合],
              ["对端已起", 核?.对端已起],
              ["架构一致", 核?.架构位?.一致],
            ].map(([k, v]) => (
              <div className="cell" key={k}>
                <strong>{k}</strong>
                <span className={v ? "pass" : "fail"}>{v ? "是" : "否"}</span>
              </div>
            ))}
          </div>
          <div className="arch-card">
            <div className="arch-head">
              <strong>架构位</strong>
              <span className={`badge ${架位?.允许 ? "ok" : "bad"}`}>
                {架位?.允许 ? "允许 · 同架" : `拒绝 · ${架位?.码 || "架位空"}`}
              </span>
            </div>
            <div className="arch-body">
              <架别 源架={架位?.源架} 目标架={架位?.目标架} 一致={架位?.一致} 徽={架位?.跨架徽} />
              <span className="arch-meta">
                来源 {架位?.来源 || "无"}
                {架位?.拒迁证号 ? ` · 拒迁证 ${架位.拒迁证号}` : ""}
              </span>
            </div>
          </div>
          <p className={`audit ${审计?.通过 ? "pass" : "fail"}`}>
            审计 {审计?.通过 ? "通过" : `未过 · ${审计?.错数 ?? "?"} 错项`}
          </p>
        </>
      );
    }
    if (stage === "拒迁证") {
      return (
        <>
          <Sheet
            rows={data.拒迁证}
            cols={["证号", "机号", "源宿", "对端宿", "源架", "目标架", "码", "态"]}
            empty="还没有拒迁证"
          />
          <div className="ops" style={{ marginTop: 16 }}>
            {(data.拒迁证 || []).slice(-1).map((z) => (
              <button key={z.证号} className="danger"
                onClick={() => act("/撕拒迁证", { 证号: z.证号 })}>
                撕掉 {z.证号}
              </button>
            ))}
          </div>
          <p className="arch-note">架别对三列：拒迁证号、目标架、源架</p>
          <Sheet rows={data.架别对} cols={["拒迁证号", "目标架", "源架"]} empty="无证可导出" />
        </>
      );
    }
    if (stage === "宿机表") {
      return (
        <>
          <Sheet rows={data.宿机表} cols={["宿号", "架别"]} />
          <div className="ops" style={{ marginTop: 16 }}>
            <button onClick={() => act("/置宿架", { 宿号: "宿甲", 架别: "x86_64" })}>宿甲 x86_64</button>
            <button onClick={() => act("/置宿架", { 宿号: "宿乙", 架别: "aarch64" })}>宿乙 aarch64</button>
            <button onClick={() => act("/置宿架", { 宿号: "宿丙", 架别: "x86_64" })}>宿丙 x86_64</button>
          </div>
          <Sheet rows={data.客机架列} cols={["机号", "架列"]} empty="客机档暂无架列" />
        </>
      );
    }
    return null;
  }, [stage, data, 核, 审计, 架位, 机号, 源宿, 对端宿]);

  const 红灯 = 架位 && !架位.允许;

  return (
    <div className="app">
      <aside className="hero">
        <h1 className="brand">活迁</h1>
        <p className="lead">预拷入轨，脏页追赶，短窗切轨，对端起卷。跨宿架构不一致即禁止开迁。</p>
        <div className={`arch-banner ${红灯 ? "bad" : "ok"}`}>
          <span className="dot" />
          <架别 源架={架位?.源架} 目标架={架位?.目标架} 一致={架位?.一致} 徽={架位?.跨架徽} />
          {架位?.拒迁证号 && <span className="cert">拒迁证 {架位.拒迁证号}</span>}
        </div>
        <nav className="spine" aria-label="迁程站点">
          {STAGES.map((s) => (
            <button
              key={s.id}
              type="button"
              className={s.id === stage ? "active" : ""}
              onClick={() => setStage(s.id)}
            >
              {s.id}
              <span className="hint">{s.hint}</span>
            </button>
          ))}
        </nav>
      </aside>
      <main className="work">
        <div className="work-head">
          <h2>{stage}</h2>
        </div>
        {flash.text ? (
          <p className={`flash${flash.bad ? " bad" : ""}`}>{flash.text}</p>
        ) : (
          <p className="flash" />
        )}
        {panel}
      </main>
    </div>
  );
}
