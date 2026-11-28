import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { get, toApiError } from '../api/client';
import { useToast } from '../components/Toast';

/** Query keys are [module, resource, params] (Section 8.3). */
export function useGet(key, url, params, options = {}) {
  return useQuery({ queryKey: [...key, params ?? null], queryFn: () => get(url, params), ...options });
}

/** Mutation with toast feedback and invalidation of the listed key prefixes. */
export function useAction(fn, { invalidate = [], success, onSuccess, quiet = false } = {}) {
  const qc = useQueryClient();
  const toast = useToast();
  return useMutation({
    mutationFn: fn,
    onSuccess: (data, vars) => {
      invalidate.forEach((k) => qc.invalidateQueries({ queryKey: k }));
      if (success) toast.success(typeof success === 'function' ? success(data, vars) : success);
      onSuccess?.(data, vars);
    },
    onError: (err) => {
      const e = toApiError(err);
      if (!quiet && e.code !== 'VALIDATION_ERROR') toast.error(e.message);
    },
  });
}

export function usePolling(key, url, seconds = 60) {
  return useQuery({
    queryKey: key, queryFn: () => get(url), refetchInterval: seconds * 1000, refetchIntervalInBackground: false,
    staleTime: seconds * 500,
  });
}
