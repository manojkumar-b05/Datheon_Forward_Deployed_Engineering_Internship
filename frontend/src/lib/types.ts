export interface User { id: string | null; email: string | null; full_name: string; tier: number; role: string; is_active: boolean; created_at: string | null; last_login: string | null }
export interface Session { access_token: string; user: User }
export interface DocRow {
  document_id: string; filename: string; file_type: string; department: string; access_tier: number; document_date: string
  ingestion_timestamp: string; status: string; error: string | null; size_bytes: number | null; page_count: number | null
  chunk_count: number; total_seconds: number | null; embedding_model: string | null; metadata_source: string | null
  timings: Record<string, number> | null
}
export interface Chunk { chunk_id: string; text: string; metadata: Record<string, string | number> }
export interface DocDetail extends DocRow { chunks: Chunk[] }
export interface DocList { total: number; items: DocRow[] }
export interface KV { key: string | number; count: number }
export interface Dashboard {
  totals: { documents: number; completed: number; failed: number; in_progress: number; chunks: number; embeddings_stored: number; processing_seconds: number; avg_docs_per_second: number }
  by_department: KV[]; by_file_type: KV[]; by_tier: KV[]; by_status: KV[]
  ingestion_timeline: { day: string; documents: number; chunks: number }[]
  recent_activity: Pick<DocRow, "document_id" | "filename" | "file_type" | "department" | "access_tier" | "status" | "chunk_count" | "total_seconds" | "ingestion_timestamp" | "error">[]
  vector_db: { collection: string; vectors: number; distance_metric: string; disk_mb: number; embedding_model: string; embedding_dim: number; model_loaded: boolean; cached_embeddings: number }
}
export interface SearchHit {
  chunk_id: string; text: string; similarity: number; document_id: string; filename: string; file_type: string; department: string
  access_tier: number; document_date: string; page_number: number | null; section: string | null; chunk_index: number; source: string
}
export interface SearchResponse { query: string; effective_max_tier: number; count: number; results: SearchHit[] }
export interface UploadResponse { accepted: number; duplicates: number; rejected: number; results: { filename: string; status: string; document_id: string | null; message: string }[] }
export interface MetaSummary { departments: KV[]; file_types: KV[]; tiers: KV[]; date_range: { min_date: string | null; max_date: string | null }; your_clearance: number }
export interface Health {
  status: string; version: string; uptime_seconds: number; process_memory_mb: number; system_memory_total_gb: number; system_memory_available_gb: number
  system_memory_percent: number; cpu_percent: number; vector_store: { ok: boolean; vectors: number | null }; embedding_model: string; model_loaded: boolean
}
export interface GraphNode { id: string; label: string; subtitle: string; status: "idle" | "active" | "ok" | "warn" | "error"; metrics: { label: string; value: string }[] }
export interface Graph {
  nodes: GraphNode[]; edges: { source: string; target: string }[]; search: { last_ms: number | null; avg_ms: number | null; samples: number }
  system: { cpu_percent: number; ram_percent: number; ram_used_gb: number; ram_total_gb: number; process_mb: number }
}
export interface EmbMap {
  count: number; points: { x: number; y: number; department: string; filename: string; access_tier: number; chunk_id: string }[]
  similarity: { labels: string[]; matrix: number[][] } | null; explained_variance: number[] | null
}
export interface Preview { chunk_id: string | null; text?: string; metadata?: Record<string, string | number>; dimensions?: number; vector_head?: number[] }
export interface Stat { mean: number; stdev: number; min: number; max: number }
export interface BenchAgg {
  batch_size: number; runs: number; failed_documents: number; chunks_per_run: number
  total_seconds: Stat; extraction_seconds: Stat; cleaning_seconds: Stat; chunking_seconds: Stat; embedding_seconds: Stat
  insertion_seconds: Stat; docs_per_second: Stat; chunks_per_second: Stat; peak_memory_mb: Stat; memory_delta_mb: Stat
}
export interface BenchRun {
  run_id: string; created_at: string; status: string; error: string | null
  config: Record<string, string | number | boolean | number[]>; results?: Record<string, number>[]; aggregates?: BenchAgg[]
}
export interface BenchStatus { running: boolean; run_id: string | null; message: string; completed_steps: number; total_steps: number }
export interface SysConfig { embedding_model: string; embedding_batch_size: number; chunking_mode: string; chunk_size_tokens: number; chunk_overlap_tokens: number; max_upload_mb: number; collection: string; distance_metric: string; tier_names: Record<string, string> }
