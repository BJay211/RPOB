import { useEffect, useMemo, useState } from 'react'
import { request } from '../services/api'

type SchoolClass = { id: number; name: string; arm: string; class_teacher_id: number | null; class_teacher: string | null }
type Teacher = { id: number; username: string; full_name: string; email: string | null; role: string }
type SubjectOffering = { id: number; name: string; course_id: number; course_name: string; school_class_id: number; class_name: string; teacher_id: number | null; teacher_name: string | null }

export function AdminAssignmentsPage() {
  const [classes, setClasses] = useState<SchoolClass[]>([])
  const [teachers, setTeachers] = useState<Teacher[]>([])
  const [subjects, setSubjects] = useState<SubjectOffering[]>([])
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  async function reload() {
    try {
      const [classRows, teacherRows, subjectRows] = await Promise.all([
        request<SchoolClass[]>('/classes'),
        request<Teacher[]>('/users'),
        request<SubjectOffering[]>('/subjects'),
      ])
      setClasses(classRows)
      setTeachers(teacherRows)
      setSubjects(subjectRows)
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load teacher assignments')
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => { void reload() }, [])

  async function assignClass(classId: number, teacherId: number) {
    setError('')
    setNotice('')
    try {
      await request(`/classes/${classId}/class-teacher`, { method: 'PUT', body: JSON.stringify({ teacher_id: teacherId }) })
      setNotice('Class teacher assignment updated.')
      await reload()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not assign class teacher')
    }
  }

  async function assignSubject(subjectId: number, teacherId: number) {
    setError('')
    setNotice('')
    try {
      await request(`/subjects/${subjectId}/teacher`, { method: 'PUT', body: JSON.stringify({ teacher_id: teacherId }) })
      setNotice('Subject teacher assignment updated.')
      await reload()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not assign subject teacher')
    }
  }

  const courseGroups = useMemo(() => [...subjects.reduce((groups, subject) => {
    const group = groups.get(subject.course_id) ?? { id: subject.course_id, name: subject.course_name, offerings: [] as SubjectOffering[] }
    group.offerings.push(subject)
    groups.set(subject.course_id, group)
    return groups
  }, new Map<number, { id: number; name: string; offerings: SubjectOffering[] }>()).values()], [subjects])
  const unassignedClasses = classes.filter((schoolClass) => schoolClass.class_teacher_id === null).length
  const unassignedSubjects = subjects.filter((subject) => subject.teacher_id === null).length

  return <>
    <header className="page-heading">
      <div><p className="eyebrow">School staffing</p><h1>Teacher allocation</h1><p className="page-subtitle">Allocate teachers to classes and subject offerings. A teacher can be responsible for a class and teach one or more subjects.</p></div>
    </header>
    {notice && <p className="success" role="status">{notice}</p>}
    {error && <p className="error" role="alert">{error}</p>}
    <section className="metrics compact-metrics">
      <article className="metric"><span>Teachers</span><strong>{teachers.length}</strong><small>Available staff accounts</small></article>
      <article className="metric"><span>Classes without a teacher</span><strong>{unassignedClasses}</strong><small>Class-teacher roles to fill</small></article>
      <article className="metric"><span>Subject offerings without a teacher</span><strong>{unassignedSubjects}</strong><small>Class-specific subject roles to fill</small></article>
    </section>
    <Panel title="Class teachers"><p className="muted">Choose one class teacher for each class and arm.</p>
      {busy ? <div className="empty-state">Loading class assignments…</div> : classes.length ? <div className="table-wrap"><table><thead><tr><th>Class and arm</th><th>Current class teacher</th><th>Assign teacher</th></tr></thead><tbody>
        {classes.map((schoolClass) => <tr key={schoolClass.id}><td><strong>{schoolClass.name} {schoolClass.arm}</strong><small>Class teacher</small></td><td>{schoolClass.class_teacher ?? 'Not assigned'}</td><td><TeacherSelect label={`Assign class teacher for ${schoolClass.name} ${schoolClass.arm}`} value={schoolClass.class_teacher_id} teachers={teachers} onChange={(id) => void assignClass(schoolClass.id, id)} /></td></tr>)}
      </tbody></table></div> : <Empty message="No classes are available for assignment." />}
    </Panel>
    <Panel title="Subject teachers"><p className="muted">Assign a teacher to each class-specific offering of a shared subject.</p>
      {busy ? <div className="empty-state">Loading subject assignments…</div> : courseGroups.length ? <div className="table-wrap"><table><thead><tr><th>Shared subject</th><th>Class offering</th><th>Current teacher</th><th>Assign teacher</th></tr></thead><tbody>
        {courseGroups.flatMap((group) => group.offerings.map((offering) => <tr key={offering.id}><td><strong>{group.name}</strong><small>{group.offerings.length} class offering{group.offerings.length === 1 ? '' : 's'}</small></td><td>{offering.class_name}</td><td>{offering.teacher_name ?? 'Not assigned'}</td><td><TeacherSelect label={`Assign ${group.name} teacher for ${offering.class_name}`} value={offering.teacher_id} teachers={teachers} onChange={(id) => void assignSubject(offering.id, id)} /></td></tr>))}
      </tbody></table></div> : <Empty message="No subject offerings are available for assignment." />}
    </Panel>
  </>
}

function TeacherSelect({ label, value, teachers, onChange }: { label: string; value: number | null; teachers: Teacher[]; onChange: (id: number) => void }) {
  return <select aria-label={label} value={value ?? ''} onChange={(event) => { if (event.target.value) onChange(Number(event.target.value)) }} disabled={!teachers.length}>
    <option value="">{teachers.length ? 'Choose teacher' : 'No teachers available'}</option>
    {teachers.map((teacher) => <option key={teacher.id} value={teacher.id}>{teacher.full_name}{teacher.email ? ` · ${teacher.email}` : ''}</option>)}
  </select>
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) { return <section className="panel"><h2>{title}</h2>{children}</section> }
function Empty({ message }: { message: string }) { return <div className="empty-state">{message}</div> }
