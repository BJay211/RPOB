import { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { request } from '../services/api'
import { filterStudents } from '../utils/filterStudents'

type ClassRow = { id: number; name: string; arm: string; class_teacher_id: number | null }
type StudentRow = { id: number; full_name: string; admission_number: string; school_class_id: number }
type StudentReport = {
  student: { id: number; full_name: string; admission_number: string }
  class: string | null
  results: { id: number | null; subject_id: number; subject: string; ca1_score: number | null; ca2_score: number | null; exam_score: number | null; total: number | null; status: string; session: string; period: string }[]
  maximum_per_subject: number
}

export function ResultsByClassPage({ audience = 'admin', teacherId }: { audience?: 'admin' | 'teacher'; teacherId?: number }) {
  const { studentId } = useParams()
  const [classes, setClasses] = useState<ClassRow[]>([])
  const [students, setStudents] = useState<StudentRow[]>([])
  const [selectedClass, setSelectedClass] = useState('')
  const [search, setSearch] = useState('')
  const [studentReport, setStudentReport] = useState<StudentReport | null>(null)
  const [session, setSession] = useState('2026/2027')
  const [period, setPeriod] = useState('First Term')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    void request<ClassRow[]>('/classes').then((rows) => {
      const visible = audience === 'teacher' ? rows.filter((row) => row.class_teacher_id === teacherId) : rows
      setClasses(visible)
      if (visible[0]) setSelectedClass(String(visible[0].id))
    }).catch((err) => setError(err instanceof Error ? err.message : 'Could not load classes'))
  }, [audience, teacherId])

  useEffect(() => {
    if (!selectedClass) return
    void request<StudentRow[]>(`/students?class_id=${selectedClass}`)
      .then(setStudents)
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load students'))
  }, [selectedClass])

  useEffect(() => {
    if (!studentId) {
      setStudentReport(null)
      return
    }
    setBusy(true)
    const query = new URLSearchParams({ session, period })
    void request<StudentReport>(`/students/${studentId}/report-card?${query}`)
      .then(setStudentReport)
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load student report'))
      .finally(() => setBusy(false))
  }, [studentId, session, period])

  const selectedClassRow = classes.find((row) => String(row.id) === selectedClass)
  const visibleStudents = useMemo(() => {
    return filterStudents(students, search)
  }, [search, students])
  const total = studentReport?.results.reduce((sum, result) => sum + (result.total ?? 0), 0) ?? 0
  return <>
    <header className="topbar"><div><p className="eyebrow">{audience === 'admin' ? 'Administration' : 'Class teacher'} · Results</p><h1>Results by class</h1><p className="muted">Choose a class to browse its students, then open a student’s report sheet.</p></div></header>
    <p className="auth-links"><Link to={audience === 'admin' ? '/admin' : '/teacher'}>{audience === 'admin' ? '← Back to Admin portal' : '← Back to Teacher portal'}</Link></p>
    {error && <p className="error" role="alert">{error}</p>}
    <section className="panel">
      <div className="form-row filters">
        <label>Class and arm<select value={selectedClass} onChange={(event) => setSelectedClass(event.target.value)}><option value="">Select class</option>{classes.map((row) => <option key={row.id} value={row.id}>{row.name} {row.arm}</option>)}</select></label>
        <label>Academic session<input value={session} onChange={(event) => setSession(event.target.value)} /></label>
        <label>Term / period<input value={period} onChange={(event) => setPeriod(event.target.value)} /></label>
      </div>
      {studentId && studentReport ? <>
        <div className="panel-heading report-title"><div><h2>{studentReport.student.full_name}</h2><p className="muted">{studentReport.student.admission_number} · {studentReport.class ?? (selectedClassRow ? `${selectedClassRow.name} ${selectedClassRow.arm}` : '')} · {session} · {period}</p></div><Link className="button-link secondary-link" to={audience === 'admin' ? '/admin/results' : '/teacher/class-results'}>← Student list</Link></div>
        <div className="table-wrap"><table><thead><tr><th>Subject</th><th>CA1 / 20</th><th>CA2 / 20</th><th>Exam / 60</th><th>Total / 100</th><th>Status</th></tr></thead><tbody>
          {studentReport.results.map((result) => <tr key={result.subject_id}><td>{result.subject}</td><td>{result.ca1_score ?? '—'}</td><td>{result.ca2_score ?? '—'}</td><td>{result.exam_score ?? '—'}</td><td>{result.total ?? '—'}</td><td><span className={`badge ${result.status.replace(/\s+/g, '-')}`}>{result.status}</span></td></tr>)}
        </tbody></table>{!busy && !studentReport.results.length && <p className="muted">No subject results have been submitted for this student in this period.</p>}</div>
        <p><strong>{studentReport.results.filter((result) => result.total !== null).length} subjects recorded · {total} total marks</strong></p>
      </> : studentId ? <p className="muted">{busy ? 'Loading report sheet…' : 'Report sheet unavailable.'}</p> : <>
        <div className="directory-controls"><h2>{selectedClassRow ? `${selectedClassRow.name} ${selectedClassRow.arm} — students` : 'Students'}</h2><label className="search-field"><span>Search this class</span><input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Student name or admission number" /></label></div>
        <div className="student-directory-list">
          {visibleStudents.map((student) => <article className="student-directory-card" key={student.id}>
            <div className="student-avatar" aria-hidden="true">{student.full_name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase()}</div>
            <div className="student-card-info"><h2>{student.full_name}</h2><p>{student.admission_number}</p></div>
            <Link className="button-link student-open" to={`${audience === 'admin' ? '/admin/results' : '/teacher/class-results'}/${student.id}`}>Open report <span aria-hidden="true">→</span></Link>
          </article>)}
        </div>
        {!classes.length && <div className="empty-state">{audience === 'teacher' ? 'You are not assigned as a class teacher yet.' : 'No classes have been created yet.'}</div>}
        {selectedClass && !visibleStudents.length && <div className="empty-state">{students.length ? 'No students match your search.' : 'No active students are registered in this class.'}</div>}
      </>}
    </section>
  </>
}
