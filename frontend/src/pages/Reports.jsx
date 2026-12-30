import { Link } from 'react-router-dom'
import DeleteInterview from '../components/DeleteInterview'
import { PageHead } from '../components/Shell'
import { Bar } from '../components/Ui'
import { formatDate, plural } from '../lib/format'
import { useProgress } from '../lib/progress'

export default function Reports() {
  const { interviews, reload } = useProgress()
  const finished = interviews.filter((i) => i.finished)
  return (
    <>
      <PageHead title="Your reports">{plural(finished.length, 'finished interview')}, newest first.</PageHead>
      <div className="table-wrap">
        <table className="reports">
          <thead>
            <tr>
              <th scope="col">Interview</th>
              <th scope="col">Overall</th>
              <th scope="col">Knowledge</th>
              <th scope="col">Soft skills</th>
              <th scope="col">
                <span className="sr-only">Delete</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {finished.map((i) => (
              <tr key={i.id}>
                <td>
                  <Link to={`/report/${i.id}`}>{i.title}</Link>
                  <small>
                    {formatDate(i.created_at)}
                    {i.suspended && ', suspended'}
                  </small>
                </td>
                <td className="overall">{i.overall ?? <span className="bar-none">No score</span>}</td>
                <td>
                  <Bar score={i.knowledge} />
                </td>
                <td>
                  <Bar score={i.soft} />
                </td>
                <td>
                  <DeleteInterview id={i.id} onDeleted={reload} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
