-- Required once for 24x7 server-side draw auto-registration.
-- Safe: grants the service_role permission to read and update the prediction ledger.
GRANT SELECT, UPDATE ON public.dlt_prediction_records TO service_role;
