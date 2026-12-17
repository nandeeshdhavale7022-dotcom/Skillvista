import { useCallback, useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { ApiError, requestJson } from './api'
import './App.css'
import type {
  ColumnMapping,
  DataQuality,
  DatasetOverview,
  EssentialSkillsPca,
  FrontendConfig,
  JobRoleAnalytics,
  PreviewPage,
  SkillAnalytics,
  StudentAnalytics,
} from './types'

const mappingFields: { key: keyof ColumnMapping; label: string }[] = [
  { key: 'job_role_col', label: 'Job role' },
  { key: 'required_technical_skills_col', label: 'Required technical skills' },
  { key: 'preferred_skills_col', label: 'Preferred skills' },
  { key: 'soft_skills_col', label: 'Soft skills' },
  { key: 'experience_level_col', label: 'Experience level' },
  { key: 'job_description_col', label: 'Job description' },
]

function getLoadErrorMessage(caught: unknown): string {
  if (caught instanceof ApiError && caught.requiresLogin) {
    return 'Your session has ended. Log in to continue.'
  }
  return caught instanceof Error ? caught.message : 'Unable to load analytics.'
}

interface DashboardPayload {
  config: FrontendConfig
  overview: DatasetOverview
  skills: SkillAnalytics
  roles: JobRoleAnalytics
  quality: DataQuality
  studentStats: StudentAnalytics
  preview: PreviewPage | null
}

function App() {
  const [config, setConfig] = useState<FrontendConfig | null>(null)
  const [overview, setOverview] = useState<DatasetOverview | null>(null)
  const [skills, setSkills] = useState<SkillAnalytics | null>(null)
  const [roles, setRoles] = useState<JobRoleAnalytics | null>(null)
  const [quality, setQuality] = useState<DataQuality | null>(null)
  const [studentStats, setStudentStats] = useState<StudentAnalytics | null>(null)
  const [preview, setPreview] = useState<PreviewPage | null>(null)
  const [pcaAnalysis, setPcaAnalysis] = useState<EssentialSkillsPca | null>(null)
  const [pcaLoading, setPcaLoading] = useState(true)
  const [pcaError, setPcaError] = useState('')
  const [selectedRole, setSelectedRole] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const fetchDashboard = useCallback(async (page = 1, role = ''): Promise<DashboardPayload> => {
    const currentConfig = await requestJson<FrontendConfig>('/analytics/frontend-config')
    const [overviewData, skillData, roleData, qualityData, studentData, previewData] =
      await Promise.all([
        requestJson<DatasetOverview>('/analytics/dataset-overview'),
        requestJson<SkillAnalytics>('/analytics/skill-frequency'),
        requestJson<JobRoleAnalytics>(
          `/analytics/job-role-analysis${role ? `?role=${encodeURIComponent(role)}` : ''}`,
        ),
        requestJson<DataQuality>('/analytics/data-quality'),
        requestJson<StudentAnalytics>('/analytics/student-skill-gaps'),
        requestJson<PreviewPage>(`/analytics/dataset-preview?page=${page}&per_page=10`),
      ])

    return {
      config: currentConfig,
      overview: overviewData,
      skills: skillData,
      roles: roleData,
      quality: qualityData,
      studentStats: studentData,
      preview: previewData.available ? previewData : null,
    }
  }, [])

  const applyDashboard = useCallback((data: DashboardPayload) => {
    setError('')
    setConfig(data.config)
    setOverview(data.overview)
    setSkills(data.skills)
    setRoles(data.roles)
    setQuality(data.quality)
    setStudentStats(data.studentStats)
    setPreview(data.preview)
    setSelectedRole(data.roles.selected_role || '')
  }, [])

  const loadDashboard = useCallback(async (page = 1, role = '') => {
    try {
      applyDashboard(await fetchDashboard(page, role))
    } catch (caught) {
      setError(getLoadErrorMessage(caught))
    } finally {
      setLoading(false)
    }
  }, [applyDashboard, fetchDashboard])

  useEffect(() => {
    let active = true
    fetchDashboard()
      .then((data) => {
        if (active) applyDashboard(data)
      })
      .catch((caught: unknown) => {
        if (active) setError(getLoadErrorMessage(caught))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [applyDashboard, fetchDashboard])

  useEffect(() => {
    let active = true
    requestJson<EssentialSkillsPca>('/analytics/essential-skills-pca')
      .then((result) => {
        if (active) setPcaAnalysis(result)
      })
      .catch((caught: unknown) => {
        if (active) setPcaError(getLoadErrorMessage(caught))
      })
      .finally(() => {
        if (active) setPcaLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  const submitAction = async (path: string, body: FormData | URLSearchParams) => {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const result = await requestJson<{ message: string }>(path, {
        method: 'POST',
        body,
      })
      setNotice(result.message)
      await loadDashboard(preview?.page ?? 1, selectedRole)
    } catch (caught) {
      if (caught instanceof ApiError && caught.requiresLogin) {
        setError('Your session has ended. Log in to continue.')
      } else {
        setError(caught instanceof Error ? caught.message : 'The requested action failed.')
      }
    } finally {
      setBusy(false)
    }
  }

  const handleUpload = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const formData = new FormData(event.currentTarget)
    if (config?.csrf_token) formData.set('csrf_token', config.csrf_token)
    void submitAction('/analytics/upload-dataset', formData)
  }

  const handleMapping = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const formData = new FormData(event.currentTarget)
    if (config?.csrf_token) formData.set('csrf_token', config.csrf_token)
    const payload = new URLSearchParams()
    formData.forEach((value, key) => payload.append(key, String(value)))
    void submitAction('/analytics/column-mapping', payload)
  }

  const handleRoleChange = async (role: string) => {
    setSelectedRole(role)
    try {
      const roleData = await requestJson<JobRoleAnalytics>(
        `/analytics/job-role-analysis?role=${encodeURIComponent(role)}`,
      )
      setRoles(roleData)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Unable to load role analytics.')
    }
  }

  const changePage = async (page: number) => {
    try {
      const next = await requestJson<PreviewPage>(
        `/analytics/dataset-preview?page=${page}&per_page=10`,
      )
      if (next.available) setPreview(next)
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Unable to load dataset preview.')
    }
  }

  const runDatasetAction = (path: string) => {
    const body = new URLSearchParams()
    if (config?.csrf_token) body.set('csrf_token', config.csrf_token)
    void submitAction(path, body)
  }

  const openLogin = () => {
    const loginUrl = config?.login_url || '/login?next=%2Fanalytics-app'
    window.location.assign(loginUrl)
  }

  const datasetAvailable = Boolean(overview?.available && overview.overview)

  return (
    <div className="analytics-app">
      <header className="app-header">
        <a className="brand" href="/dashboard" aria-label="SkillVista dashboard">
          <span className="brand-mark">S</span>
          <span>SkillVista <small>Analytics</small></span>
        </a>
        <nav className="header-links" aria-label="Main navigation">
          <a href="/dashboard">Dashboard</a>
          <a href="/intelligent-analytics">Classic analytics</a>
          {config?.csrf_token && (
            <form method="post" action="/logout">
              <input type="hidden" name="csrf_token" value={config.csrf_token} />
              <button type="submit" className="link-button">Log out</button>
            </form>
          )}
        </nav>
      </header>

      <main className="page-shell">
        <section className="page-heading">
          <div>
            <p className="eyebrow">Placement data &middot; Live backend</p>
            <h1>Intelligent Data Analytics</h1>
            <p className="heading-copy">
              Explore job qualifications, skill demand, and anonymized student readiness.
            </p>
          </div>
          {datasetAvailable && (
            <div className="dataset-pill">
              <span className="status-dot" />
              {overview?.filename}
            </div>
          )}
        </section>

        {error && (
          <div className="alert alert-error" role="alert">
            <span>{error}</span>
            {error.includes('Log in') && (
              <button type="button" className="button button-primary" onClick={openLogin}>
                Log in
              </button>
            )}
          </div>
        )}
        {notice && <div className="alert alert-success" role="status">{notice}</div>}
        <EssentialSkillsPcaPanel
          analysis={pcaAnalysis}
          loading={pcaLoading}
          error={pcaError}
        />

        {loading && !overview ? (
          <section className="panel loading-panel" aria-live="polite">
            Loading analytics from the Flask backend…
          </section>
        ) : (
          <>
            <section className="panel dataset-panel">
              <div className="panel-heading">
                <div>
                  <h2>Placement dataset</h2>
                  <p>
                    {datasetAvailable
                      ? `${overview?.filename} · ${overview?.upload_status ?? 'loaded'}`
                      : 'No active dataset is available.'}
                  </p>
                </div>
                {config?.is_admin && <span className="role-badge">Administrator</span>}
              </div>

              {config?.is_admin ? (
                <div className="management-grid">
                  <form className="management-card" onSubmit={handleUpload}>
                    <h3>{datasetAvailable ? 'Replace active dataset' : 'Upload a dataset'}</h3>
                    <label className="field-label" htmlFor="dataset-file">CSV file</label>
                    <input
                      id="dataset-file"
                      name="dataset_file"
                      type="file"
                      accept=".csv,text/csv"
                      required
                    />
                    <button className="button button-primary" type="submit" disabled={busy}>
                      {busy ? 'Working…' : 'Upload CSV'}
                    </button>
                  </form>

                  {datasetAvailable && (
                    <form className="management-card mapping-form" onSubmit={handleMapping}>
                      <h3>Column mapping</h3>
                      <div className="mapping-grid">
                        {mappingFields.map((field) => (
                          <label className="field-label" key={field.key}>
                            {field.label}
                            <select
                              name={field.key}
                              defaultValue={overview?.mapping?.[field.key] ?? ''}
                            >
                              <option value="">Not present</option>
                              {(overview?.columns ?? []).map((column) => (
                                <option key={column} value={column}>{column}</option>
                              ))}
                            </select>
                          </label>
                        ))}
                      </div>
                      <button className="button button-primary" type="submit" disabled={busy}>
                        Save mapping
                      </button>
                    </form>
                  )}
                </div>
              ) : (
                <p className="access-note">
                  Dataset upload and mapping are restricted to administrators.
                </p>
              )}
            </section>

            {datasetAvailable && overview?.overview ? (
              <>
                <section className="stats-grid" aria-label="Dataset summary">
                  <StatCard label="Job records" value={overview.overview.total_records} />
                  <StatCard label="Columns" value={overview.overview.total_columns} />
                  <StatCard label="Job roles" value={overview.overview.unique_job_roles} />
                  <StatCard label="Technical skills" value={overview.overview.unique_technical_skills} />
                  <StatCard label="Missing cells" value={overview.overview.total_missing_values} />
                </section>

                {overview.overview.skipped_reasons?.length > 0 && (
                  <div className="alert alert-info">
                    {overview.overview.skipped_reasons.join(' ')}
                  </div>
                )}

                {config?.is_admin && (
                  <section className="action-row" aria-label="Dataset actions">
                    <button
                      className="button button-secondary"
                      type="button"
                      disabled={busy}
                      onClick={() => runDatasetAction('/analytics/clean-dataset')}
                    >
                      Create cleaned copy
                    </button>
                    <button
                      className="button button-secondary"
                      type="button"
                      disabled={busy}
                      onClick={() => runDatasetAction('/analytics/recompute')}
                    >
                      Recompute analytics
                    </button>
                    <a className="button button-secondary" href="/analytics/download/original">
                      Download original CSV
                    </a>
                    {overview.cleaned_available && (
                      <a className="button button-secondary" href="/analytics/download/cleaned">
                        Download cleaned CSV
                      </a>
                    )}
                  </section>
                )}

                <section className="content-grid">
                  <Panel title="Most requested technical skills" subtitle="Frequency across job records">
                    <BarList items={skills?.top_technical_skills ?? []} />
                  </Panel>
                  <Panel title="Soft skills" subtitle="Frequency across job records">
                    {(skills?.top_soft_skills ?? []).length > 0 ? (
                      <BarList items={skills?.top_soft_skills ?? []} />
                    ) : (
                      <EmptyNote>This dataset does not include a mapped soft-skills column.</EmptyNote>
                    )}
                  </Panel>
                  <Panel title="Role distribution" subtitle="Job records grouped by title">
                    <div className="role-filter">
                      <label className="field-label" htmlFor="role-filter">Select a role</label>
                      <select
                        id="role-filter"
                        value={selectedRole}
                        onChange={(event) => void handleRoleChange(event.target.value)}
                      >
                        {(roles?.role_counts ?? []).map((item) => (
                          <option key={item.role} value={item.role}>
                            {item.role} ({item.count})
                          </option>
                        ))}
                      </select>
                    </div>
                    <BarList
                      items={(roles?.role_counts ?? []).map((item) => ({
                        name: item.role,
                        count: item.count,
                      }))}
                    />
                  </Panel>
                  <Panel
                    title="Skills for selected role"
                    subtitle={roles?.selected_role || 'Choose a role'}
                  >
                    <BarList items={roles?.selected_role_skills ?? []} />
                  </Panel>
                  <Panel title="Data quality" subtitle="Missing values by column">
                    <BarList
                      items={(quality?.columns_with_missing ?? []).map((item) => ({
                        name: item.column,
                        count: item.missing_count,
                      }))}
                    />
                    {(quality?.suggestions ?? []).length > 0 && (
                      <ul className="suggestion-list">
                        {quality?.suggestions.map((suggestion) => (
                          <li key={suggestion}>{suggestion}</li>
                        ))}
                      </ul>
                    )}
                  </Panel>
                  <Panel title="Student readiness" subtitle="Anonymized aggregate analytics">
                    {studentStats?.has_data ? (
                      <>
                        <div className="readiness-summary">
                          <strong>{studentStats.total_analyses}</strong>
                          <span>completed analyses</span>
                          <strong>
                            {studentStats.average_readiness_score == null
                              ? '—'
                              : `${studentStats.average_readiness_score}%`}
                          </strong>
                          <span>average readiness</span>
                        </div>
                        <BarList
                          items={(studentStats.top_missing_skills ?? []).map((item) => ({
                            name: item.name,
                            count: item.count,
                          }))}
                        />
                      </>
                    ) : (
                      <EmptyNote>No student skill-gap analyses are available yet.</EmptyNote>
                    )}
                  </Panel>
                </section>

                <section className="panel preview-panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Dataset preview</h2>
                      <p>
                        {preview
                          ? `${preview.total_rows.toLocaleString()} records`
                          : 'Preview unavailable'}
                      </p>
                    </div>
                    {preview && (
                      <div className="pagination">
                        <button
                          className="button button-secondary"
                          type="button"
                          disabled={preview.page <= 1}
                          onClick={() => void changePage(preview.page - 1)}
                        >
                          Previous
                        </button>
                        <span>Page {preview.page} of {preview.total_pages}</span>
                        <button
                          className="button button-secondary"
                          type="button"
                          disabled={preview.page >= preview.total_pages}
                          onClick={() => void changePage(preview.page + 1)}
                        >
                          Next
                        </button>
                      </div>
                    )}
                  </div>
                  {preview && <PreviewTable preview={preview} />}
                </section>
              </>
            ) : !loading && (
              <section className="panel empty-dataset">
                <h2>No placement CSV dataset is loaded</h2>
                <p>
                  {config?.is_admin
                    ? 'Upload a CSV above to populate role, skill, and data-quality analytics.'
                    : 'Ask an administrator to load a placement dataset.'}
                </p>
              </section>
            )}
          </>
        )}
      </main>
    </div>
  )
}

function StatCard({ label, value }: { label: string; value: number }) {
  return (
    <article className="stat-card">
      <span>{label}</span>
      <strong>{value.toLocaleString()}</strong>
    </article>
  )
}

function Panel({
  title,
  subtitle,
  children,
}: {
  title: string
  subtitle: string
  children: ReactNode
}) {
  return (
    <article className="panel chart-panel">
      <div className="panel-title">
        <h2>{title}</h2>
        <p>{subtitle}</p>
      </div>
      {children}
    </article>
  )
}

function BarList({ items }: { items: { name: string; count: number }[] }) {
  if (items.length === 0) return <EmptyNote>No data is available for this view.</EmptyNote>
  const max = Math.max(...items.map((item) => item.count), 1)
  return (
    <div className="bar-list">
      {items.slice(0, 10).map((item) => (
        <div className="bar-row" key={item.name}>
          <span className="bar-label" title={item.name}>{item.name}</span>
          <span className="bar-track">
            <span className="bar-fill" style={{ width: `${(item.count / max) * 100}%` }} />
          </span>
          <strong>{item.count}</strong>
        </div>
      ))}
    </div>
  )
}

function PreviewTable({ preview }: { preview: PreviewPage }) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>{preview.columns.map((column) => <th key={column}>{column}</th>)}</tr>
        </thead>
        <tbody>
          {preview.rows.map((row, rowIndex) => (
            <tr key={`${preview.page}-${rowIndex}`}>
              {preview.columns.map((column) => (
                <td key={column}>{row[column] ?? ''}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function EmptyNote({ children }: { children: ReactNode }) {
  return <p className="empty-note">{children}</p>
}

function EssentialSkillsPcaPanel({
  analysis,
  loading,
  error,
}: {
  analysis: EssentialSkillsPca | null
  loading: boolean
  error: string
}) {
  return (
    <section className="panel pca-panel" aria-labelledby="pca-heading">
      <div className="panel-heading">
        <div>
          <h2 id="pca-heading">Essential skills — PCA</h2>
          <p>Supplementary occupation skill analysis; the placement dataset remains unchanged.</p>
        </div>
      </div>
      {loading && <EmptyNote>Calculating principal components…</EmptyNote>}
      {!loading && error && <div className="alert alert-error" role="alert">{error}</div>}
      {!loading && !error && analysis && (
        <>
          <p className="pca-summary">
            {analysis.source_filename} · {analysis.occupation_count.toLocaleString()} occupations ·{' '}
            {analysis.skill_count} skills · {analysis.imputed_cells.toLocaleString()} ratings imputed.
            {' '}PC1 and PC2 explain {analysis.total_variance_explained_percent}% of the variance
            in {analysis.rating_scale} ratings.
          </p>
          <div className="pca-unique-skills" aria-label="Unique essential skills">
            {analysis.unique_skills.map((skill) => (
              <span className="pca-skill-chip" key={skill}>{skill}</span>
            ))}
          </div>
          <div className="pca-component-grid">
            {analysis.components.map((component) => (
              <article className="pca-component" key={component.name}>
                <div className="panel-title">
                  <h3>{component.name}</h3>
                  <p>{component.explained_variance_percent}% of variance explained</p>
                </div>
                <h4>Strongest skill loadings</h4>
                <PcaLoadingList items={component.top_skill_loadings} />
                <h4>Highest-scoring occupations</h4>
                <ol className="pca-occupation-list">
                  {component.highest_scoring_occupations.map((occupation) => (
                    <li key={occupation.title}>
                      <span>{occupation.title}</span>
                      <strong>{occupation.score.toFixed(3)}</strong>
                    </li>
                  ))}
                </ol>
              </article>
            ))}
          </div>
        </>
      )}
    </section>
  )
}

function PcaLoadingList({
  items,
}: {
  items: { name: string; loading: number }[]
}) {
  const max = Math.max(...items.map((item) => Math.abs(item.loading)), 0.0001)
  return (
    <div className="pca-loading-list">
      {items.map((item) => (
        <div className="pca-loading-row" key={item.name}>
          <span className="bar-label" title={item.name}>{item.name}</span>
          <span className="pca-loading-track">
            <span
              className={`pca-loading-fill ${item.loading < 0 ? 'negative' : 'positive'}`}
              style={{ width: `${(Math.abs(item.loading) / max) * 100}%` }}
            />
          </span>
          <strong>{item.loading.toFixed(3)}</strong>
        </div>
      ))}
    </div>
  )
}

export default App
