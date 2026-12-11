import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { API_BASE, request, SessionUser } from '../services/api'

type ClassRow = { id: number; name: string; arm: string; class_teacher_id: number | null }
type ReportRow = {
  student: { id: number; full_name: string; admission_number: string }
  class: string
  subjects: {
    id: number
    subject: string
    ca1_score: number
    ca2_score: number
    exam_score: number
    total: number
    status: string
  }[]
  required_subjects: string[]
  complete: boolean
}
type AssignmentRequest = { status: string; assignments: { class_name: string; class_teacher: boolean; subjects: { name: string }[] }[] }

export function TeacherDashboard({ user }: { user: SessionUser }) {
  const [classes, setClasses] = useState<ClassRow[]>([])
  const [selectedClass, setSelectedClass] = useState('')
  const [reports, setReports] = useState<ReportRow[]>([])
  const [session, setSession] = useState('2026/2027')
  const [period, setPeriod] = useState('First Term')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [assignmentNotice, setAssignmentNotice] = useState(sessionStorage.getItem('assignment-request-notice') ?? '')
  const [assignmentRequest, setAssignmentRequest] = useState<AssignmentRequest | null>(null)

  useEffect(() => {
    void request<AssignmentRequest | null>('/teacher-assignment-requests/mine')
      .then((row) => { if (row?.status === 'pending') setAssignmentRequest(row) })
      .catch(() => undefined)
    if (assignmentNotice) {
      sessionStorage.removeItem('assignment-request-notice')
      setAssignmentNotice('')
    }
  }, [assignmentNotice])

  useEffect(() => {
    void request<ClassRow[]>('/classes').then((rows) => {
      setClasses(rows)
      if (rows[0]) setSelectedClass(String(rows[0].id))
    }).catch((err) => setError(err instanceof Error ? err.message : 'Could not load assigned classes'))
  }, [])

  useEffect(() => {
    if (!selectedClass) return
    setBusy(true)
    const query = new URLSearchParams({ session, period })
    void request<ReportRow[]>(`/classes/${selectedClass}/report-cards?${query}`)
      .then(setReports)
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load class results'))
      .finally(() => setBusy(false))
  }, [selectedClass, session, period])

  async function downloadWorkbook() {
    if (!selectedClass) return
    setError('')
    try {
      const token = sessionStorage.getItem('access_token')
      const query = new URLSearchParams({ session, period })
      const response = await fetch(`${API_BASE}/classes/${selectedClass}/report-cards/export.xlsx?${query}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      })
      if (!response.ok) throw new Error('Could not generate the Excel report')
      const url = URL.createObjectURL(await response.blob())
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `class-${selectedClass}-reports.xlsx`
      anchor.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not download workbook')
    }
  }

  const isClassTeacher = classes.find((row) => String(row.id) === selectedClass)?.class_teacher_id === user.id
  return <>
    <header className="topbar"><div><p className="eyebrow">Teacher workspace</p><h1>Hello, {user.full_name}</h1></div></header>
    {error && <p className="error" role="alert">{error}</p>}
    {assignmentNotice && <p className="success" role="status">{assignmentNotice}</p>}
    {assignmentRequest && <section className="panel"><h2>Assignment request awaiting review</h2><p className="muted">Your requested teaching assignments are pending Admin/Principal approval:</p><ul>{assignmentRequest.assignments.map((item) => <li key={item.class_name}>{item.class_name}{item.class_teacher ? ' · Class teacher' : ''}{item.subjects.length ? ` · ${item.subjects.map((subject) => subject.name).join(', ')}` : ''}</li>)}</ul></section>}
    <section className="panel">
      <h2>Result generation</h2>
      <p className="muted">Upload or snap the marked subject sheet. Check the extracted marks, correct anything needed, then submit to update each student’s report.</p>
      <Link className="button-link" to="/teacher/results">Open result generation</Link>
    </section>
    {classes.some((row) => row.class_teacher_id === user.id) && <section className="panel"><h2>Class results</h2><p className="muted">Browse students in your class and open their complete subject report sheets.</p><Link className="button-link" to="/teacher/class-results">Open class results</Link></section>}
    {!classes.length && <section className="panel"><h2>Your account is ready</h2><p className="muted">A Principal/Admin will assign your classes and subjects. Assigned work will appear here.</p></section>}
    {!!classes.length && <section className="panel">
      <div className="panel-heading"><div><h2>{isClassTeacher ? 'Class results and report cards' : 'My subject results'}</h2><p className="muted">Results from each submitted subject are added to the existing student report. Student records are not duplicated.</p></div>
        <button className="secondary" onClick={() => void downloadWorkbook()}>Download Excel workbook</button>
      </div>
      <div className="form-row filters">
        <label>Class and arm<select value={selectedClass} onChange={(event) => setSelectedClass(event.target.value)}>{classes.map((row) => <option key={row.id} value={row.id}>{row.name} {row.arm}</option>)}</select></label>
        <label>Academic session<input value={session} onChange={(event) => setSession(event.target.value)} /></label>
        <label>Period<input value={period} onChange={(event) => setPeriod(event.target.value)} /></label>
      </div>
      <div className="table-wrap"><table><thead><tr><th>Student</th><th>Admission number</th><th>Subject results</th><th>Progress</th><th>Print</th></tr></thead><tbody>
        {reports.map((row) => <tr key={row.student.id}><td>{row.student.full_name}</td><td>{row.student.admission_number}</td><td>{row.subjects.map((subject) => <div key={subject.id}>{subject.subject}: {subject.ca1_score}/20 + {subject.ca2_score}/20 + {subject.exam_score}/60 = {subject.total}/100 <small>({subject.status})</small></div>)}</td><td>{row.subjects.length}/{row.required_subjects.length} entered{isClassTeacher ? ' · all class subjects' : ''}</td><td><button className="secondary" onClick={() => window.print()}>Print results</button></td></tr>)}
      </tbody></table>{!busy && !reports.length && <p className="muted">No marks entered for this class and period yet.</p>}</div>
    </section>}
  </>
}
