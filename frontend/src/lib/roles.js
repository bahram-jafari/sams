export const ADMIN = 'ADMIN';
export const TEACHER = 'TEACHER';
export const STUDENT = 'STUDENT';

/** Sidebar entries per role (UI-003): only functions the role may use are shown. */
export const NAV = {
  STUDENT: [
    { to: '/dashboard', label: 'Dashboard' }, { to: '/courses', label: 'My courses' }, { to: '/assignments', label: 'Assignments' },
    { to: '/exams', label: 'Examinations' }, { to: '/attendance', label: 'Attendance' }, { to: '/grades', label: 'Grades' },
    { to: '/notifications', label: 'Notifications' },
  ],
  TEACHER: [
    { to: '/dashboard', label: 'Dashboard' }, { to: '/courses', label: 'My courses' }, { to: '/announcements', label: 'Announcements' },
    { to: '/notifications', label: 'Notifications' },
  ],
  ADMIN: [
    { to: '/dashboard', label: 'Dashboard' }, { to: '/admin/users', label: 'Users' }, { to: '/admin/courses', label: 'Courses' },
    { to: '/admin/grade-bands', label: 'Grade bands' }, { to: '/admin/exam-conflicts', label: 'Exam conflicts' },
    { to: '/announcements', label: 'Announcements' }, { to: '/admin/audit-log', label: 'Audit log' }, { to: '/notifications', label: 'Notifications' },
  ],
};
export const ROLE_LABEL = { ADMIN: 'Administrator', TEACHER: 'Teacher', STUDENT: 'Student' };
