export const API_BASE = (process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000").replace(/\/$/, "");

export type Option = { value: string; label: string };
export type ScaleItem = { value: number; label: string };

export type Question = {
  id: string;
  kind: "core" | "followup" | "clarify";
  type: "condition" | "likert7" | "scenario" | "rank" | "open" | "clarify";
  chapter: string;
  chapter_name: string;
  flavor: string;
  statement: string;
  options: Option[];
  scale?: ScaleItem[];
  select?: number;
  max_length?: number;
  intro?: string;
};

export type Progress = { answered: number; total_estimate: number; chapter: string | null; chapter_name: string };

export type Dimension = { id: string; name: string; neg: string; pos: string; value: number };

export type Result = {
  session_id: string;
  role: { id: string; name: string; track: string; track_name: string; track_color: string; subfields: string; portrait: string };
  ip: {
    id: string;
    name: string;
    glyph: string;
    catchphrase: string;
    abilities: string[];
    main_color: string;
    accent_color: string;
    art: string | null;
  };
  gene_code: string;
  fit_percent: number;
  confidence: string;
  dimensions: Dimension[];
  top_interests: { id: string; name: string; value: number }[];
  knowledge: { summary: string; thresholds: string[]; updated_at: string };
  warnings: string[];
  notices: string[];
  trace: string[];
  mode: string;
  disclaimer: string;
};

export type QuestEvent =
  | { type: "question"; payload: Question; progress: Progress; notices?: string[] }
  | { type: "clarify"; payload: Question; progress: Progress; notices?: string[] }
  | {
      type: "transition";
      payload: { chapter: string; chapter_name: string; text: string; question: Question };
      progress: Progress;
      notices?: string[];
    }
  | { type: "result"; payload: Result; progress: Progress };

export type ClassInfo = {
  id: string;
  name: string;
  track: string;
  track_name: string;
  track_color: string;
  subfields: string;
  portrait: string;
  knowledge: {
    summary: string;
    daily_work: string[];
    core_skills: string[];
    growth_path: string[];
    thresholds: string[];
    starter_quests: string[];
    updated_at: string;
    sources: string[];
  };
  ip: { id: string; name: string; glyph: string; catchphrase: string; main_color: string; art: string | null };
};

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    });
  } catch {
    throw new ApiError(0, "连不上服务器。请确认后端已经启动，然后重试。");
  }
  if (!res.ok) {
    let msg =
      res.status === 422
        ? "请求的参数不正确（例如测评模式无效），请从首页重新开始。"
        : res.status === 429
          ? "开始测评的次数太多了，请稍后再试。"
          : res.status >= 500
            ? "服务器暂时出了问题，请稍后重试。"
            : `请求失败（${res.status}），请稍后重试。`;
    try {
      const body = await res.json();
      // the API's own messages are Chinese strings; validation errors (422) are lists and keep the text above
      if (typeof body.detail === "string") msg = body.detail;
    } catch {
      /* keep the generic message */
    }
    throw new ApiError(res.status, msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => call<{deep_available: boolean}>("/api/health", { cache: "no-store" }),
  start: (mode: string) => call<{ session_id: string; event: QuestEvent }>("/api/sessions", { method: "POST", body: JSON.stringify({ mode }) }),
  current: (id: string) => call<{ session_id: string; event: QuestEvent }>(`/api/sessions/${id}`),
  answer: (id: string, question_id: string, value: unknown) =>
    call<{ session_id: string; event: QuestEvent }>(`/api/sessions/${id}/answers`, {
      method: "POST",
      body: JSON.stringify({ question_id, value }),
    }),
  back: (id: string) => call<{ session_id: string; event: QuestEvent }>(`/api/sessions/${id}/back`, { method: "POST" }),
  result: (id: string) => call<Result>(`/api/sessions/${id}/result`),
  remove: (id: string) => call<{ deleted: boolean }>(`/api/sessions/${id}`, { method: "DELETE" }),
  classes: () => call<{ tracks: Record<string, { name: string; color: string }>; classes: ClassInfo[] }>("/api/classes"),
  posterUrl: (id: string) => `${API_BASE}/api/sessions/${id}/poster.png`,
  posterDownloadUrl: (id: string) => `${API_BASE}/api/sessions/${id}/poster.png?download=1`,
  reportUrl: (id: string) => `${API_BASE}/api/sessions/${id}/report`,
  artUrl: (path: string | null) => (path ? `${API_BASE}${path}` : null),
};

const KEY = process.env.NEXT_PUBLIC_DEMO === "1" ? "careercompass.demo.v2" : "careercompass.session";

export const savedSession = {
  get(): string | null {
    try {
      return window.localStorage.getItem(KEY);
    } catch {
      return null;
    }
  },
  set(id: string) {
    try {
      window.localStorage.setItem(KEY, id);
    } catch {
      /* storage unavailable: progress simply is not resumable */
    }
  },
  clear() {
    try {
      window.localStorage.removeItem(KEY);
    } catch {
      /* ignore */
    }
  },
};
