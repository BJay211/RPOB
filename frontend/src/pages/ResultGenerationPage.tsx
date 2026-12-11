import { ChangeEvent, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { API_BASE, request } from '../services/api'

type ClassRow = { id: number; name: string; arm: string }
type SubjectRow = { id: number; name: string; school_class_id: number; class_name: string; teacher_id: number | null }
type Student = { id: number; full_name: string; admission_number: string; school_class_id: number }
type ScoreRow = {
  id: number | null
  full_name: string
  admission_number: string
  school_class_id?: number
  ca1_score: number | null
  ca2_score: number | null
  exam_score: number | null
  matched: boolean
  is_new?: boolean
  ambiguous?: boolean
}
type UploadResponse = { id: number; status: string; message: string; ocr_text: string | null; scores: ScoreRow[]; matched_count: number; new_student_count: number; roster_count: number }

export function ResultGenerationPage() {
  const [classes, setClasses] = useState<ClassRow[]>([])
  const [subjects, setSubjects] = useState<SubjectRow[]>([])
  const [students, setStudents] = useState<Student[]>([])
  const [selectedClass, setSelectedClass] = useState('')
  const [selectedSubject, setSelectedSubject] = useState('')
  const [session, setSession] = useState('2026/2027')
  const [period, setPeriod] = useState('First Term')
  const [scoreRows, setScoreRows] = useState<ScoreRow[]>([])
  const [documentId, setDocumentId] = useState<number | null>(null)
  const [ocrText, setOcrText] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    void Promise.all([request<ClassRow[]>('/classes'), request<SubjectRow[]>('/subjects')])
      .then(([classRows, subjectRows]) => {
        setClasses(classRows)
        setSubjects(subjectRows)
        const firstAssigned = subjectRows[0]
        if (firstAssigned) {
          setSelectedClass(String(firstAssigned.school_class_id))
          setSelectedSubject(String(firstAssigned.id))
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load assigned subjects'))
  }, [])

  useEffect(() => {
    if (!selectedClass) {
      setStudents([])
      setScoreRows([])
      return
    }
    void request<Student[]>(`/students?class_id=${selectedClass}`).then((rows) => {
      setStudents(rows)
      setScoreRows(rows.map((student) => ({ ...student, ca1_score: null, ca2_score: null, exam_score: null, matched: false })))
    }).catch((err) => setError(err instanceof Error ? err.message : 'Could not load class roster'))
  }, [selectedClass])

  const assignedSubjects = useMemo(
    () => subjects.filter((subject) => String(subject.school_class_id) === selectedClass),
    [subjects, selectedClass],
  )

  function selectClass(value: string) {
    setSelectedClass(value)
    const firstSubject = subjects.find((subject) => String(subject.school_class_id) === value)
    setSelectedSubject(firstSubject ? String(firstSubject.id) : '')
    setDocumentId(null)
    setOcrText('')
  }

  function selectSubject(value: string) {
    setSelectedSubject(value)
    setDocumentId(null)
    setOcrText('')
    setScoreRows(students.map((student) => ({ ...student, ca1_score: null, ca2_score: null, exam_score: null, matched: false })))
  }

  function editScore(index: number, key: 'ca1_score' | 'ca2_score' | 'exam_score', value: string) {
    const number = value === '' ? null : Number(value)
    setScoreRows((rows) => rows.map((row, rowIndex) => rowIndex === index ? { ...row, [key]: number } : row))
  }

  function editAdmissionNumber(index: number, value: string) {
    setScoreRows((rows) => rows.map((row, rowIndex) => rowIndex === index
      ? { ...row, admission_number: value, ambiguous: value.trim() ? false : row.ambiguous }
      : row))
  }

  async function uploadSheet(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    if (!file || !selectedSubject) return
    setError('')
    setMessage('Reading the uploaded sheet…')
    setBusy(true)
    const form = new FormData()
    form.append('file', file)
    try {
      const token = sessionStorage.getItem('access_token')
      const query = new URLSearchParams({ session, period })
      const response = await fetch(`${API_BASE}/subjects/${selectedSubject}/documents?${query}`, {
        method: 'POST', headers: token ? { Authorization: `Bearer ${token}` } : {}, body: form,
      })
      const result = await response.json() as UploadResponse | { detail?: string }
      if (!response.ok) throw new Error('detail' in result ? result.detail : 'Could not read the uploaded sheet')
      const upload = result as UploadResponse
      setDocumentId(upload.id)
      setScoreRows(upload.scores)
      setOcrText(upload.ocr_text ?? '')
      setMessage(`${upload.message} Read ${upload.roster_count} student rows.`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not read the uploaded sheet')
      setMessage('')
    } finally {
      setBusy(false)
      event.target.value = ''
    }
  }

  async function downloadTemplate() {
    if (!selectedSubject) return
    setError('')
    try {
      const token = sessionStorage.getItem('access_token')
      const response = await fetch(`${API_BASE}/subjects/${selectedSubject}/result-template.xlsx`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      })
      if (!response.ok) throw new Error('Could not download the Excel template')
      const url = URL.createObjectURL(await response.blob())
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `subject-${selectedSubject}-result-template.xlsx`
      anchor.click()
      URL.revokeObjectURL(url)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not download the Excel template')
    }
  }

  async function submitResults() {
    setError('')
    setMessage('')
    if (scoreRows.some((row) => row.ambiguous && !row.admission_number.trim())) {
      setError('The sheet has duplicate or ambiguous student names. Add admission numbers to distinguish them.')
      return
    }
    const incomplete = scoreRows.some((row) =>
      !row.full_name.trim()
      || (row.ambiguous && !row.admission_number.trim())
      || !Number.isInteger(row.ca1_score) || row.ca1_score! < 0 || row.ca1_score! > 20
      || !Number.isInteger(row.ca2_score) || row.ca2_score! < 0 || row.ca2_score! > 20
      || !Number.isInteger(row.exam_score) || row.exam_score! < 0 || row.exam_score! > 60,
    )
    if (!scoreRows.length) {
      setError('There are no student rows to submit. Upload a result sheet first.')
      return
    }
    if (incomplete) {
      setError('Check every student row. CA1 and CA2 must be 0–20, and Exam must be 0–60.')
      return
    }
    setBusy(true)
    try {
      const result = await request<{ students: number; created_students: number }>(`/subjects/${selectedSubject}/results`, {
        method: 'POST',
        body: JSON.stringify({
          session,
          period,
          document_id: documentId,
          scores: scoreRows.map(({ id, full_name, admission_number, ca1_score, ca2_score, exam_score }) => ({
            student_id: id,
            student_name: full_name,
            admission_number: admission_number || null,
            ca1_score,
            ca2_score,
            exam_score,
          })),
        }),
      })
      setMessage(`Submitted ${result.students} results. Added ${result.created_students} new student records. Each report shows CA1 + CA2 + Exam out of 100.`)
      setDocumentId(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not submit results')
    } finally {
      setBusy(false)
    }
  }

  return <>
    <header className="topbar"><p className="eyebrow">Teacher workspace</p><h1>Generate subject results</h1><p className="muted">Choose the assigned class and subject, upload the marked sheet, verify the marks, then generate each student’s report entry.</p></header>
    <p className="auth-links"><Link to="/teacher">← Back to teacher portal</Link></p>
    {message && <p className="success" role="status">{message}</p>}
    {error && <p className="error" role="alert">{error}</p>}
    {!subjects.length && <section className="panel"><h2>No subject assignments yet</h2><p className="muted">Ask the Principal/Admin to assign a subject to your Teacher account.</p></section>}
    {!!subjects.length && <>
      <section className="panel">
        <h2>1. Select assessment</h2>
        <div className="form-row">
          <label>Class and arm<select value={selectedClass} onChange={(event) => selectClass(event.target.value)}>{classes.map((row) => <option key={row.id} value={row.id}>{row.name} {row.arm}</option>)}</select></label>
          <label>Assigned subject<select value={selectedSubject} onChange={(event) => selectSubject(event.target.value)}>{assignedSubjects.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}</select></label>
          <label>Academic session<input value={session} disabled={documentId !== null} onChange={(event) => setSession(event.target.value)} /></label>
          <label>Term / period<input value={period} disabled={documentId !== null} onChange={(event) => setPeriod(event.target.value)} /></label>
        </div>
        <p className="muted">Mark scheme: CA1 / 20 + CA2 / 20 + Exam / 60 = 100. Existing names are reused; new names in the uploaded sheet are added once when you submit. New rows without admission numbers receive a generated ID.</p>
      </section>
      {!!selectedSubject && <section className="panel">
        <div className="panel-heading"><div><h2>2. Upload, snap, or use the Excel template</h2><p className="muted">Excel/CSV sheets are read by column. Image OCR is best-effort; always verify the result before submitting.</p></div><button type="button" className="secondary" onClick={() => void downloadTemplate()}>Download Excel template</button></div>
        <label>Upload or snap a marked result sheet<input type="file" accept="image/jpeg,image/png,application/pdf,.xlsx,.csv" capture="environment" onChange={uploadSheet} disabled={busy} /></label>
        <p className="muted">Recognized headings include Name, CA 1, CA 2, and Exams, or admission_number / student_name, CA1, CA2, and Exam. Photos are OCR-processed when Tesseract is installed on the backend.</p>
        {ocrText && <details><summary>View OCR text for checking</summary><pre className="ocr-preview">{ocrText}</pre></details>}
      </section>}
      {!!selectedSubject && <section className="panel">
        <div className="panel-heading"><div><h2>3. Verify marks and generate report entries</h2><p className="muted">Correct student names, admission numbers, and marks before submitting. Existing students are reused; new records are added only when you confirm.</p></div><button onClick={() => void submitResults()} disabled={busy || !scoreRows.length}>{busy ? 'Working…' : 'Submit and update reports'}</button></div>
        {!scoreRows.length && <p className="muted">No rows are ready yet. Upload a sheet or make sure students are registered in this class.</p>}
        {!!scoreRows.length && <div className="table-wrap"><table><thead><tr><th>Match status</th><th>Admission number</th><th>Student</th><th>CA1 / 20</th><th>CA2 / 20</th><th>Exam / 60</th><th>Total / 100</th></tr></thead><tbody>
          {scoreRows.map((row, index) => <tr key={row.id ?? `${row.full_name}-${index}`}><td>{row.ambiguous ? 'Add admission no.' : row.is_new ? 'New on submit' : row.matched ? 'Matched to class roster' : 'Check / enter'}</td><td>{row.id === null ? <input aria-label={`${row.full_name} admission number`} placeholder="Optional; generated if blank" value={row.admission_number} onChange={(event) => editAdmissionNumber(index, event.target.value)} /> : row.admission_number}</td><td>{row.full_name}</td>
            <td><input aria-label={`${row.full_name} CA1`} type="number" min="0" max="20" value={row.ca1_score ?? ''} onChange={(event) => editScore(index, 'ca1_score', event.target.value)} /></td>
            <td><input aria-label={`${row.full_name} CA2`} type="number" min="0" max="20" value={row.ca2_score ?? ''} onChange={(event) => editScore(index, 'ca2_score', event.target.value)} /></td>
            <td><input aria-label={`${row.full_name} exam`} type="number" min="0" max="60" value={row.exam_score ?? ''} onChange={(event) => editScore(index, 'exam_score', event.target.value)} /></td>
            <td>{row.ca1_score !== null && row.ca2_score !== null && row.exam_score !== null ? row.ca1_score + row.ca2_score + row.exam_score : '—'}</td>
          </tr>)}
        </tbody></table></div>}
      </section>}
    </>}
  </>
}
