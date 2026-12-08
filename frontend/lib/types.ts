export type Session = {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
};

export type Source = {
  document_id: string;
  title: string;
  source: string;
  excerpt: string;
  score: number;
  chunk_index?: number;
};

export type ToolTrace = {
  name: string;
  arguments: Record<string, unknown>;
  preview: string;
};

export type StepTrace = {
  agent: string;
  provider: string;
  model: string;
  output: string;
  tools: ToolTrace[];
  status?: "start" | "done";
};

export type Trace = {
  tasks: string[];
  reason?: string;
  steps: StepTrace[];
  sources: Source[];
};

export type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  agent?: string | null;
  model?: string | null;
  trace?: Trace | null;
  created_at: string;
};

export type ResearchDocument = {
  id: string;
  title: string;
  source: string;
  preview: string;
  chunk_count: number;
  created_at: string;
};

export type SystemStatus = {
  database: string;
  documents: number;
  memory_chunks: number;
  routing_mode: string;
  embedding_backend: string;
  providers: {
    openai: { configured: boolean; model: string };
    llama: { reachable: boolean; model: string; base_url: string };
  };
};

export type LiveRun = {
  stage: string;
  reason: string;
  tasks: string[];
  steps: StepTrace[];
  sources: Source[];
  memoryPreview: string;
};

export type RunEvent =
  | { event: "status"; data: { stage: string } }
  | { event: "route"; data: { tasks: string[]; reason: string } }
  | {
      event: "tool";
      data: {
        name: string;
        agent: string;
        arguments: Record<string, unknown>;
        preview: string;
        sources?: Source[];
      };
    }
  | {
      event: "step";
      data: {
        agent: string;
        status: "start" | "done";
        model: string;
        provider: string;
        output?: string;
        tools?: ToolTrace[];
      };
    }
  | { event: "done"; data: { message: Message } }
  | { event: "error"; data: { detail: string } };
