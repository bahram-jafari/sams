import { useState } from 'react';
import { Link } from 'react-router-dom';

import { useAuth } from '../auth/AuthContext';
import { Async, Card, DataTable, Empty, PageHeader, Pager, StatusBadge, TextField } from '../components/ui';
import { useGet } from '../hooks/useApi';

export default function Courses() {
  const { user } = useAuth();
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const query = useGet(['courses', 'mine'], '/me/courses/', { page, page_size: 50 });
  return (
    <>
      <PageHeader title="My courses" subtitle={user.role === 'TEACHER' ? 'Courses you teach.' : 'Courses you are enrolled in.'} />
      <div className="mb-4 max-w-sm"><TextField label="Search by code or title" value={search} onChange={(e) => setSearch(e.target.value)} /></div>
      <Async query={query} isEmpty={(d) => d.results.length === 0} empty={<Empty title="No courses yet">{user.role === 'TEACHER' ? 'An administrator assigns courses to you.' : 'An administrator enrolls you in courses.'}</Empty>}>
        {(d) => {
          const rows = d.results.filter((c) => `${c.code} ${c.title}`.toLowerCase().includes(search.toLowerCase()));
          return (
            <Card>
              {rows.length === 0 ? <Empty title="No course matches your search" /> : (
                <DataTable caption="Courses" rows={rows} columns={[
                  { key: 'code', header: 'Code', render: (c) => <Link className="font-semibold text-lapis-700 underline" to={`/courses/${c.id}`}>{c.code}</Link> },
                  { key: 'title', header: 'Title' }, { key: 'term', header: 'Term' },
                  { key: 'instructor_name', header: 'Instructor' }, { key: 'credit_hours', header: 'Credits' },
                  { key: 'status', header: 'Status', render: (c) => <StatusBadge status={c.status} /> }]} />
              )}
              <Pager page={page} count={d.count} pageSize={50} onPage={setPage} />
            </Card>
          );
        }}
      </Async>
    </>
  );
}
