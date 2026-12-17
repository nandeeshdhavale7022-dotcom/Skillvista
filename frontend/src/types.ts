export interface FrontendConfig {
  is_admin: boolean
  csrf_token: string
  login_url: string
}

export interface ColumnMapping {
  job_role_col: string | null
  required_technical_skills_col: string | null
  preferred_skills_col: string | null
  soft_skills_col: string | null
  experience_level_col: string | null
  job_description_col: string | null
}

export interface DatasetSummary {
  total_records: number
  total_columns: number
  unique_job_roles: number
  unique_technical_skills: number
  unique_soft_skills: number
  total_missing_values: number
  duplicate_rows_count: number
  skipped_reasons: string[]
}

export interface DatasetOverview {
  available: boolean
  filename?: string
  upload_status?: string
  cleaned_available: boolean
  columns: string[]
  mapping: ColumnMapping
  overview: DatasetSummary | null
}

export interface SkillCount {
  name: string
  count: number
}

export interface SkillAnalytics {
  available: boolean
  top_technical_skills: SkillCount[]
  top_soft_skills: SkillCount[]
  shared_skills: { name: string; role_count: number }[]
  role_specific_skills: Record<string, string[]>
  skills_by_role: Record<string, SkillCount[]>
}

export interface JobRoleAnalytics {
  available: boolean
  selected_role: string
  selected_role_skills: SkillCount[]
  role_counts: { role: string; count: number }[]
  role_comparison: {
    role: string
    required_tech_count: number
    preferred_count: number
    soft_count: number
  }[]
  experience_distribution: { level: string; count: number }[]
}

export interface DataQuality {
  available: boolean
  total_missing_values: number
  duplicate_rows_count: number
  columns_with_missing: { column: string; missing_count: number }[]
  inconsistent_roles: string[][]
  inconsistent_skills: { canonical: string; variants: string[] }[]
  suggestions: string[]
}

export interface StudentAnalytics {
  has_data: boolean
  total_analyses: number
  average_readiness_score: number | null
  top_missing_skills: SkillCount[]
  overall_breakdown: {
    matched: number
    partially_matched: number
    missing: number
  }
}

export interface EssentialSkillsPca {
  available: boolean
  source_filename: string
  rating_scale: string
  occupation_count: number
  skill_count: number
  unique_skills: string[]
  imputed_cells: number
  total_variance_explained_percent: number
  components: {
    name: string
    explained_variance_percent: number
    top_skill_loadings: { name: string; loading: number }[]
    highest_scoring_occupations: { title: string; score: number }[]
  }[]
}

export interface PreviewPage {
  available: boolean
  columns: string[]
  rows: Record<string, string>[]
  page: number
  per_page: number
  total_rows: number
  total_pages: number
}
