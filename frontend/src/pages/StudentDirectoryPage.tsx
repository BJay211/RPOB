import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { request } from '../services/api'
import { filterStudents } from '../utils/filterStudents'

type ClassRow = { id: number; name: string; arm: string }
type StudentRow = { id: number; full_name: string; admission_number: string; school_class_id: number }

export function StudentDirectoryPage() {
  const [classes, setClasses] = useState<ClassRow[]>([])
  const [students, setStudents] = useState<StudentRow[]>([])
  const [selectedClass, setSelectedClass] = useState('all')
  const [search, setSearch] = useState('')
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    void Promise.all([request<ClassRow[]>('/classes'), request<StudentRow[]>('/students')])
      .then(([classRows, studentRows]) => {
        setClasses(classRows)
        setStudents(studentRows)
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load the student directory'))
      .finally(() => setBusy(false))
  }, [])

  const visibleStudents = useMemo(() => {
    return filterStudents(students, search, selectedClass)
  }, [search, selectedClass, students])

  const classById = new Map(classes.map((row) => [row.id, `${row.name} ${row.arm}`]))
  const selectedClassName = selectedClass === 'all'
    ? 'All classes'
    : classById.get(Number(selectedClass)) ?? 'Selected class'

  return <>
    <header className="page-heading">
      <div><p className="eyebrow">School directory</p><h1>All students</h1><p className="page-subtitle">Browse every student, filter by class, or search by name or admission number.</p></div>
      <Link className="button-link" to="/admin">Administration</Link>
    </header>
    {error && <p className="error" role="alert">{error}</p>}
    <section className="metrics compact-metrics">
      <article className="metric"><span>Students shown</span><strong>{visibleStudents.length}</strong></article>
      <article className="metric"><span>Classes</span><strong>{classes.length}</strong></article>
      <article className="metric"><span>Current view</span><strong className="metric-text">{selectedClassName}</strong></article>
    </section>
    <section className="panel directory-panel">
      <div className="directory-controls">
        <label className="search-field"><span>Search students</span><input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Type a student name or admission number" autoComplete="off" /></label>
        <label>Filter by class<select value={selectedClass} onChange={(event) => setSelectedClass(event.target.value)}><option value="all">All classes</option>{classes.map((row) => <option key={row.id} value={row.id}>{row.name} {row.arm}</option>)}</select></label>
      </div>
      {busy ? <div className="empty-state"><span className="loading-dot"/>Loading students…</div>
        : visibleStudents.length ? <div className="student-directory-list">
          {visibleStudents.map((student) => <article className="student-directory-card" key={student.id}>
            <div className="student-avatar" aria-hidden="true">{student.full_name.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase()}</div>
            <div className="student-card-info"><h2>{student.full_name}</h2><p>{student.admission_number}</p></div>
            <span className="class-pill">{classById.get(student.school_class_id) ?? 'Class not found'}</span>
            <Link className="button-link student-open" to={`/admin/results/${student.id}`}>Open report <span aria-hidden="true">→</span></Link>
          </article>)}
        </div> : <div className="empty-state"><strong>No students found</strong><span>Try another name or change the class filter.</span></div>}
    </section>
  </>
}
