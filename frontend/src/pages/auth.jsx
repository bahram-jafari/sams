import { useState } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';

import { api } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { Button, FormError, TextField } from '../components/ui';
import { useToast } from '../components/Toast';
import { useForm } from '../hooks/useForm';

function Shell({ title, subtitle, children }) {
  return (
    <div className="grid min-h-screen md:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside className="hidden flex-col justify-between bg-lapis-900 p-10 text-white md:flex">
        <p className="font-display text-2xl font-semibold tracking-wide">SAMS</p>
        <div>
          <p className="font-display text-4xl font-semibold leading-tight">Your courses, deadlines and results in one place.</p>
          <p className="mt-4 max-w-md text-lapis-100">Assignments, examinations, attendance and grades for students, teachers and administrators.</p>
        </div>
        <p className="text-sm text-lapis-100">Student Academic Management System</p>
      </aside>
      <main className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm">
          <h1 className="text-3xl font-semibold">{title}</h1>
          {subtitle && <p className="mb-6 mt-1 text-sm text-muted">{subtitle}</p>}
          {children}
        </div>
      </main>
    </div>
  );
}

export function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const form = useForm({ email: '', password: '' });
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    form.clearErrors();
    const missing = {};
    if (!form.values.email.trim()) missing.email = 'Enter your e-mail address.';
    if (!form.values.password) missing.password = 'Enter your password.';
    if (Object.keys(missing).length) return form.setFieldErrors(missing);
    setBusy(true);
    try {
      const user = await login(form.values.email.trim(), form.values.password);
      navigate(user.must_change_password ? '/change-password' : location.state?.from?.pathname || '/dashboard', { replace: true });
    } catch (err) {
      form.applyError(err);
    } finally { setBusy(false); }
  };

  return (
    <Shell title="Sign in" subtitle="Use the account created for you by the administrator.">
      <form onSubmit={submit} className="space-y-4" noValidate>
        <FormError error={form.formError} />
        <TextField label="E-mail" type="email" autoComplete="username" autoFocus {...form.bind('email')} />
        <TextField label="Password" type="password" autoComplete="current-password" {...form.bind('password')} />
        <Button type="submit" loading={busy} className="w-full">Sign in</Button>
        <p className="text-center text-sm"><Link to="/forgot-password" className="font-medium text-lapis-700 underline">Forgot your password?</Link></p>
      </form>
    </Shell>
  );
}

export function ForgotPassword() {
  const form = useForm({ email: '' });
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    if (!form.values.email.trim()) return form.setFieldErrors({ email: 'Enter your e-mail address.' });
    setBusy(true);
    try { await api.post('/auth/password-reset/', { email: form.values.email.trim() }); setSent(true); }
    catch (err) { form.applyError(err); } finally { setBusy(false); }
  };
  return (
    <Shell title="Reset your password" subtitle="We will send a link that works for 60 minutes.">
      {sent ? (
        <div className="space-y-4 text-sm" role="status">
          <p className="rounded-md bg-ok-50 p-3 text-ok-700">If the account exists, a reset link has been sent.</p>
          <Link to="/login" className="font-medium text-lapis-700 underline">Back to sign in</Link>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4" noValidate>
          <FormError error={form.formError} />
          <TextField label="E-mail" type="email" autoComplete="username" autoFocus {...form.bind('email')} />
          <Button type="submit" loading={busy} className="w-full">Send reset link</Button>
          <p className="text-center text-sm"><Link to="/login" className="font-medium text-lapis-700 underline">Back to sign in</Link></p>
        </form>
      )}
    </Shell>
  );
}

export function ResetPassword() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const toast = useToast();
  const form = useForm({ new_password: '', confirm: '' });
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    if (form.values.new_password !== form.values.confirm) return form.setFieldErrors({ confirm: 'The passwords do not match.' });
    setBusy(true);
    try {
      await api.post('/auth/password-reset/confirm/', { token: params.get('token') || '', new_password: form.values.new_password });
      toast.success('Password changed. Sign in with the new password.');
      navigate('/login', { replace: true });
    } catch (err) { form.applyError(err); } finally { setBusy(false); }
  };
  return (
    <Shell title="Choose a new password" subtitle="At least 10 characters with an upper-case letter, a lower-case letter and a digit.">
      <form onSubmit={submit} className="space-y-4" noValidate>
        <FormError error={form.formError || (form.errors.token ? 'This reset link is not valid or has expired.' : '')} />
        <TextField label="New password" type="password" autoComplete="new-password" {...form.bind('new_password')} />
        <TextField label="Repeat new password" type="password" autoComplete="new-password" {...form.bind('confirm')} />
        <Button type="submit" loading={busy} className="w-full">Save password</Button>
      </form>
    </Shell>
  );
}

export function ChangePassword() {
  const { user, refreshUser } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const form = useForm({ current_password: '', new_password: '', confirm: '' });
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    if (form.values.new_password !== form.values.confirm) return form.setFieldErrors({ confirm: 'The passwords do not match.' });
    setBusy(true);
    try {
      await api.post('/auth/change-password/', { current_password: form.values.current_password, new_password: form.values.new_password });
      await refreshUser();
      toast.success('Password changed.');
      navigate('/dashboard', { replace: true });
    } catch (err) { form.applyError(err); } finally { setBusy(false); }
  };
  return (
    <div className="max-w-md">
      <h1 className="text-3xl font-semibold">Change password</h1>
      {user.must_change_password && <p className="mb-4 mt-2 rounded-md bg-saffron-50 p-3 text-sm text-saffron-800" role="status">You are using a temporary password. Choose your own to continue.</p>}
      <form onSubmit={submit} className="mt-4 space-y-4" noValidate>
        <FormError error={form.formError} />
        <TextField label="Current password" type="password" autoComplete="current-password" {...form.bind('current_password')} />
        <TextField label="New password" type="password" autoComplete="new-password" hint="At least 10 characters with an upper-case letter, a lower-case letter and a digit." {...form.bind('new_password')} />
        <TextField label="Repeat new password" type="password" autoComplete="new-password" {...form.bind('confirm')} />
        <Button type="submit" loading={busy}>Save password</Button>
      </form>
    </div>
  );
}
