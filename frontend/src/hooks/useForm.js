import { useCallback, useState } from 'react';

import { fieldError, toApiError } from '../api/client';

/** Small controlled-form helper: values, field errors from the server, and a general form error. */
export function useForm(initial) {
  const [values, setValues] = useState(initial);
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState('');

  const setValue = useCallback((name, value) => setValues((v) => ({ ...v, [name]: value })), []);
  const bind = (name) => ({
    name,
    value: values[name] ?? '',
    error: errors[name] || '',
    onChange: (e) => setValue(name, e.target.value),
  });
  const bindCheck = (name) => ({ name, checked: !!values[name], onChange: (e) => setValue(name, e.target.checked) });

  /** Map a failed request to field errors; returns true when the error was a validation error. */
  const applyError = useCallback((err) => {
    const e = toApiError(err);
    const next = {};
    Object.keys(e.details || {}).forEach((k) => { next[k] = fieldError(e.details, k); });
    setErrors(next);
    const hasFieldErrors = Object.keys(next).length > 0;
    setFormError(hasFieldErrors && e.code === 'VALIDATION_ERROR' ? '' : e.message);
    return e;
  }, []);

  const clearErrors = useCallback(() => { setErrors({}); setFormError(''); }, []);
  const setFieldErrors = useCallback((obj) => { setErrors(obj); setFormError(''); }, []);
  const reset = useCallback((next) => { setValues(next ?? initial); setErrors({}); setFormError(''); }, [initial]);

  return { values, setValue, setValues, bind, bindCheck, errors, formError, applyError, clearErrors, setFieldErrors, reset };
}
