import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';

import { useAuth } from './auth/AuthContext';
import Layout from './components/Layout';
import { Loading } from './components/ui';
import { ADMIN, STUDENT, TEACHER } from './lib/roles';
import { ChangePassword, ForgotPassword, Login, ResetPassword } from './pages/auth';
import { Notifications, Profile } from './pages/misc';

// Route-level code splitting keeps the initial bundle small (NFR-PERF-003).
const Dashboard = lazy(() => import('./pages/Dashboard'));
const Courses = lazy(() => import('./pages/Courses'));
const CourseDetail = lazy(() => import('./pages/CourseDetail'));
const StudentAssignments = lazy(() => import('./pages/Assignments').then((m) => ({ default: m.StudentAssignments })));
const AssignmentPage = lazy(() => import('./pages/Assignments').then((m) => ({ default: m.AssignmentPage })));
const StudentExams = lazy(() => import('./pages/Exams').then((m) => ({ default: m.StudentExams })));
const StudentAttendance = lazy(() => import('./pages/Attendance').then((m) => ({ default: m.StudentAttendance })));
const StudentGrades = lazy(() => import('./pages/Grades').then((m) => ({ default: m.StudentGrades })));
const Users = lazy(() => import('./pages/Admin').then((m) => ({ default: m.Users })));
const AdminCourses = lazy(() => import('./pages/Admin').then((m) => ({ default: m.AdminCourses })));
const GradeBands = lazy(() => import('./pages/Admin').then((m) => ({ default: m.GradeBands })));
const ExamConflicts = lazy(() => import('./pages/Admin').then((m) => ({ default: m.ExamConflicts })));
const AuditLog = lazy(() => import('./pages/Admin').then((m) => ({ default: m.AuditLog })));
const Announcements = lazy(() => import('./pages/Admin').then((m) => ({ default: m.Announcements })));

function RequireAuth() {
  const { status, user } = useAuth();
  const location = useLocation();
  if (status === 'loading') return <div className="p-8"><Loading label="Starting" /></div>;
  if (status !== 'auth') return <Navigate to="/login" replace state={{ from: location }} />;
  // BR-PERM-008: a temporary password must be changed first
  if (user.must_change_password && location.pathname !== '/change-password') return <Navigate to="/change-password" replace />;
  return <Layout />;
}

function RequireRole({ roles, children }) {
  const { user } = useAuth();
  if (!roles.includes(user.role)) {
    return <div className="rounded-md border border-line bg-white p-6"><h1 className="text-2xl font-semibold">Not permitted</h1><p className="mt-2 text-sm text-muted">Your role cannot open this page.</p></div>;
  }
  return children;
}

const only = (roles, el) => <RequireRole roles={roles}>{el}</RequireRole>;

export default function App() {
  return (
    <Suspense fallback={<div className="p-8"><Loading /></div>}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route element={<RequireAuth />}>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/change-password" element={<ChangePassword />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/profile" element={<Profile />} />
          <Route path="/notifications" element={<Notifications />} />
          <Route path="/courses" element={only([STUDENT, TEACHER], <Courses />)} />
          <Route path="/courses/:id" element={<CourseDetail />} />
          <Route path="/assignments" element={only([STUDENT], <StudentAssignments />)} />
          <Route path="/assignments/:id" element={<AssignmentPage />} />
          <Route path="/exams" element={only([STUDENT], <StudentExams />)} />
          <Route path="/attendance" element={only([STUDENT], <StudentAttendance />)} />
          <Route path="/grades" element={only([STUDENT], <StudentGrades />)} />
          <Route path="/announcements" element={only([ADMIN, TEACHER], <Announcements />)} />
          <Route path="/admin/users" element={only([ADMIN], <Users />)} />
          <Route path="/admin/courses" element={only([ADMIN], <AdminCourses />)} />
          <Route path="/admin/grade-bands" element={only([ADMIN], <GradeBands />)} />
          <Route path="/admin/exam-conflicts" element={only([ADMIN], <ExamConflicts />)} />
          <Route path="/admin/audit-log" element={only([ADMIN], <AuditLog />)} />
          <Route path="*" element={<div className="p-6"><h1 className="text-2xl font-semibold">Page not found</h1></div>} />
        </Route>
      </Routes>
    </Suspense>
  );
}
