import { useCallback, useEffect, useState } from 'react'
import { AdminDashboard } from './AdminDashboard'
import { API_BASE, request, SessionUser } from '../services/api'

type ClassRow = { id: number; name: string; arm: string; class_teacher: string | null }
type SubjectResult = { id: number; subject: string; ca1_score: number; ca2_score: number; exam_score: number; total: number; status: string }
type ReportRow = {
  report_card_id: number | null
  student: { id: number; full_name: string; admission_number: string }
  class: string
  session: string
  period: string
  subjects: SubjectResult[]
  required_subjects: string[]
  ready_for_approval: boolean
  complete: boolean
}

export function PrincipalDashboard({ user }: { user: SessionUser }) {
  const [tab, setTab] = useState<'overview' | 'school'>('overview')
  const [classes, setClasses] = useState<ClassRow[]>([])
  const [reports, setReports] = useState<ReportRow[]>([])
  const [session, setSession] = useState('2026/2027')
  const [period, setPeriod] = useState('First Term')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    setBusy(true)
    setError('')
    try {
      const classRows = await request<ClassRow[]>('/classes')
      const byClass = await Promise.all(classRows.map((row) =>
        request<ReportRow[]>(`/classes/${row.id}/report-cards?session=${encodeURIComponent(session)}&period=${encodeURIComponent(period)}`),
      ))
      setClasses(classRows)
      setReports(byClass.flat())
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load school results')
    } finally {
      setBusy(false)
    }
  }, [period, session])

  useEffect(() => { void load() }, [load])

  async function approve(reportCardId: number) {
    setError('')
    setMessage('')
    try {
      await request(`/report-cards/${reportCardId}/approve`, { method: 'POST' })
      setMessage('All subject results on the student report card were approved together.')
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not approve result')
    }
  }

  async function downloadClass(classId: number) {
    setError('')
    try {
      const token = sessionStorage.getItem('access_token')
      const query = new URLSearchParams({ session, period })
      const response = await fetch(`${API_BASE}/classes/${classId}/report-cards/export.xlsx?${query}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      })
      if (!response.ok) throw new Error('Could not generate the student report workbook')
      const url = URL.createObjectURL(await response.blob())
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `class-${classId}-reports.xlsx`
      anchor.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not download the report workbook')
    }
  }

  const allResults = reports.flatMap((row) => row.subjects)
  const pending = allResults.filter((row) => row.status === 'submitted').length
  const approved = allResults.filter((row) => row.status === 'approved').length
  const complete = reports.filter((row) => row.complete).length
  const ready = reports.filter((row) => row.ready_for_approval && !row.complete).length

  return <>
    <header className="topbar"><div><p className="eyebrow">Principal portal</p><h1>Welcome, {user.full_name}</h1><p className="muted">School-wide results oversight and approvals.</p></div></header>
    {message && <p className="success" role="status">{message}</p>}
    {error && <p className="error" role="alert">{error}</p>}
    <div className="portal-tabs" role="tablist" aria-label="Principal portal sections">
      <button className={tab === 'overview' ? 'tab-active' : 'secondary'} onClick={() => setTab('overview')}>Results overview</button>
      <button className={tab === 'school' ? 'tab-active' : 'secondary'} onClick={() => setTab('school')}>School setup & teacher assignments</button>
    </div>
    {tab === 'school' ? <AdminDashboard user={user}/> : <>
    <section className="metrics">
      <Metric label="Classes / arms" count={classes.length}/>
      <Metric label="Students on report lists" count={reports.length}/>
      <Metric label="Awaiting approval" count={pending}/>
      <Metric label="Approved subject results" count={approved}/>
    </section>
    <section className="panel">
      <div className="panel-heading"><div><h2>Academic result monitoring</h2><p className="muted">{complete} report cards fully approved · {ready} ready for whole-card approval · {reports.length} student report cards total.</p></div><button className="secondary" onClick={() => window.print()}>Print overview</button></div>
      <form className="form-row filters" onSubmit={(event) => { event.preventDefault(); void load() }}>
        <label>Academic session<input value={session} onChange={(event) => setSession(event.target.value)} /></label>
        <label>Period<input value={period} onChange={(event) => setPeriod(event.target.value)} /></label>
        <button disabled={busy}>{busy ? 'Loading…' : 'Refresh results'}</button>
      </form>
      <div className="table-wrap"><table><thead><tr><th>Class</th><th>Class teacher</th><th>Students</th><th>Submission progress</th><th>Student workbooks</th></tr></thead><tbody>
        {classes.map((row) => {
          const classReports = reports.filter((report) => report.class === `${row.name} ${row.arm}`)
          const submitted = classReports.reduce((total, report) => total + report.subjects.length, 0)
          const expected = classReports.reduce((total, report) => total + report.required_subjects.length, 0)
          return <tr key={row.id}><td>{row.name} {row.arm}</td><td>{row.class_teacher ?? 'Not assigned'}</td><td>{classReports.length}</td><td>{submitted}/{expected} subject results entered</td><td><button className="secondary" onClick={() => void downloadClass(row.id)}>Download Excel</button></td></tr>
        })}
      </tbody></table></div>
    </section>
    <section className="panel"><div className="panel-heading"><div><h2>Student report-card approval</h2><p className="muted">A report card can only be approved when every subject offered in that class has a submitted result for the student. Approval updates all subjects together.</p></div></div>
      <div className="table-wrap"><table><thead><tr><th>Student</th><th>Admission no.</th><th>Class</th><th>Subjects submitted</th><th>Approval</th><th>Action</th></tr></thead><tbody>
        {reports.map((report) => <tr key={report.student.id}><td>{report.student.full_name}</td><td>{report.student.admission_number}</td><td>{report.class}</td><td>{report.subjects.length}/{report.required_subjects.length}</td><td>{report.complete ? 'Approved' : report.ready_for_approval ? 'Ready to approve' : 'Waiting for all subjects'}</td><td><button disabled={!report.ready_for_approval || !report.report_card_id} onClick={() => report.report_card_id && void approve(report.report_card_id)}>{report.complete ? 'Approved' : 'Approve full report'}</button></td></tr>)}
      </tbody></table>{!busy && !reports.length && <p className="muted">No student report cards are available for this class and period.</p>}</div>
    </section>
    <section className="panel"><div className="panel-heading"><div><h2>Submitted subject results</h2><p className="muted">Individual marks are shown below for review. Approvals are performed on the complete student report card, not one subject at a time.</p></div></div>
      <div className="table-wrap"><table><thead><tr><th>Student</th><th>Admission no.</th><th>Class</th><th>Subject</th><th>CA1 / 20</th><th>CA2 / 20</th><th>Exam / 60</th><th>Total / 100</th><th>Status</th></tr></thead><tbody>
        {reports.flatMap((report) => report.subjects.map((subject) => <tr key={subject.id}>
          <td>{report.student.full_name}</td><td>{report.student.admission_number}</td><td>{report.class}</td><td>{subject.subject}</td>
          <td>{subject.ca1_score}/20</td><td>{subject.ca2_score}/20</td><td>{subject.exam_score}/60</td><td>{subject.total}/100</td>
          <td><span className={`badge ${subject.status}`}>{subject.status}</span></td>
        </tr>))}
      </tbody></table>{!busy && !allResults.length && <p className="muted">No submitted results found for this session and period.</p>}</div>
    </section>
    </>}
  </>
}

function Metric({ label, count }: { label: string; count: number }) {
  return <article className="metric"><span>{label}</span><strong>{count}</strong></article>
}
