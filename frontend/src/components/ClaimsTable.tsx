import React, { useMemo } from 'react';
import Paper from '@mui/material/Paper';
import Table from '@mui/material/Table';
import TableBody from '@mui/material/TableBody';
import TableCell from '@mui/material/TableCell';
import TableContainer from '@mui/material/TableContainer';
import TableHead from '@mui/material/TableHead';
import TableRow from '@mui/material/TableRow';
import Typography from '@mui/material/Typography';
import CircularProgress from '@mui/material/CircularProgress';
import Box from '@mui/material/Box';
import MenuItem from '@mui/material/MenuItem';
import TextField from '@mui/material/TextField';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { appealDaysLeft } from '../utils/appeal.ts'
import {
  ALL_STATUSES,
  CLAIM_STATUSES,
  parseStatusFilter,
  type Claim,
  type StatusFilter,
} from '../types/claims.ts'
import { todayIso } from '../utils/format.ts'



type ClaimRowWithDaysLeft = Claim & {
  days_left: number | '-';
};

/** 0 = appeal window open, 1 = no denial received date, 2 = appeal window closed. */
const deadlineGroup = (row: ClaimRowWithDaysLeft): number =>
  row.days_left === '-' ? 1 : row.days_left < 0 ? 2 : 0;

type ClaimsTableProps = {
  claims: Claim[];
  isLoading?: boolean;
  emptyMessage?: string;
  /** Status selected when the URL has no ?status=. Defaults to all statuses. */
  defaultStatusFilter?: StatusFilter;
};

const parseMoney = (value: string | number): number => {
  if (typeof value === 'number') return Number.isFinite(value) ? value : 0;
  const cleaned = value.replace(/[^0-9.-]/g, '');
  const num = Number(cleaned);
  return Number.isFinite(num) ? num : 0;
};

const toCurrency = (value: string | number) =>
  new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(parseMoney(value));

const ClaimsTable: React.FC<ClaimsTableProps> = ({
  claims,
  isLoading = false,
  emptyMessage = 'No claims found.',
  defaultStatusFilter = ALL_STATUSES,
}) => {
  const navigate = useNavigate();
  const location = useLocation();
  // The status filter lives in the URL (?status=...) so refresh, Back and shared links keep it.
  const [searchParams, setSearchParams] = useSearchParams();
  const statusFilter = parseStatusFilter(searchParams.get('status'), defaultStatusFilter);
  // Remember the list's filter so "Back to claims" on the detail page returns to it.
  const linkState = { listSearch: location.search };

  function changeStatusFilter(next: StatusFilter): void {
    setSearchParams(next === defaultStatusFilter ? {} : { status: next }, { replace: true });
  }

  const rows: ClaimRowWithDaysLeft[] = useMemo(() => {
    const today = todayIso();
    return claims
      .filter((c) => statusFilter === ALL_STATUSES || c.status === statusFilter)
      .map((c): ClaimRowWithDaysLeft => ({
        ...c,
        days_left: c.denial_received_date ? appealDaysLeft(c.denial_received_date, today) : '-',
      }))
      // Priority order:
      //   1. appeal window still open: fewest days left first;
      //   2. no denial received date ("-");
      //   3. appeal window closed (negative days left): the money is gone, so these go to the bottom.
      // Within each group, ties go to the claim with the most money still owed (outstanding).
      .sort((a, b) => {
        const group = deadlineGroup(a) - deadlineGroup(b);
        if (group !== 0) return group;
        if (a.days_left !== '-' && b.days_left !== '-' && a.days_left !== b.days_left) {
          return a.days_left - b.days_left;
        }
        return b.outstanding - a.outstanding;
      });
  }, [claims, statusFilter]);

  const filterBar = (
    <Box sx={{ display: 'flex', justifyContent: 'flex-end', mb: 1.5 }}>
      <TextField
        select
        size="small"
        label="Status"
        value={statusFilter}
        onChange={(e) => changeStatusFilter(parseStatusFilter(e.target.value, defaultStatusFilter))}
        sx={{ minWidth: 180 }}
      >
        <MenuItem value={ALL_STATUSES}>All statuses</MenuItem>
        {CLAIM_STATUSES.map((s) => (
          <MenuItem key={s} value={s}>
            {s}
          </MenuItem>
        ))}
      </TextField>
    </Box>
  );

  if (isLoading) {
    return (
      <>
        {filterBar}
        <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
          <CircularProgress size={28} />
        </Box>
      </>
    );
  }

  if (!rows.length) {
    return (
      <>
        {filterBar}
        <Typography variant="body2" color="text.secondary">
          {emptyMessage}
        </Typography>
      </>
    );
  }

  return (
    <>
    {filterBar}
    <TableContainer component={Paper} elevation={0} sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 2 }}>
      <Table size="small" aria-label="claims table">
        <TableHead
          sx={{
            '& .MuiTableCell-head': {
              backgroundColor: 'grey.100',
              color: 'text.primary',
              fontWeight: 600,
              whiteSpace: 'nowrap',
              borderBottom: '2px solid',
              borderBottomColor: 'divider',
            },
          }}
        >
          <TableRow>
            <TableCell>Claim #</TableCell>
            <TableCell align="right">Days Left</TableCell>
            <TableCell>Account</TableCell>
            <TableCell>Patient</TableCell>
            <TableCell>Payer</TableCell>
            <TableCell>Date of Service</TableCell>
            <TableCell>Denial Date</TableCell>
            <TableCell>Denial Received</TableCell>
            <TableCell>Status</TableCell>
            <TableCell align="right">Billed</TableCell>
            <TableCell align="right">Expected</TableCell>
            <TableCell align="right">Outstanding</TableCell>
            <TableCell>Denial Reason</TableCell>
            <TableCell>Next Follow-up</TableCell>
            <TableCell>Created</TableCell>
          </TableRow>
        </TableHead>

        <TableBody>
          {rows.map((row) => (
            <TableRow
              key={row.id}
              hover
              sx={{ cursor: 'pointer' }}
              onClick={() => void navigate(`/claims/${row.id}`, { state: linkState })}
            >
              <TableCell className="mono">
                <Link to={`/claims/${row.id}`} state={linkState} onClick={(e) => e.stopPropagation()}>
                  {row.claim_number}
                </Link>
              </TableCell>
              <TableCell align="right">{row.days_left}</TableCell>
              <TableCell>{row.account_id}</TableCell>
              <TableCell>{row.patient_ref}</TableCell>
              <TableCell>{(row.payer_name || '').trim() || '-'}</TableCell>
              <TableCell>{row.date_of_service || '-'}</TableCell>
              <TableCell>{row.denial_date ?? '-'}</TableCell>
              <TableCell>{row.denial_received_date ?? '-'}</TableCell>
              <TableCell>{row.status || '-'}</TableCell>
              <TableCell align="right">{toCurrency(row.billed_amount)}</TableCell>
              <TableCell align="right">{toCurrency(row.expected_amount)}</TableCell>
              <TableCell align="right">{toCurrency(row.outstanding)}</TableCell>
              <TableCell>{row.denial_reason ?? '-'}</TableCell>
              <TableCell>{row.next_follow_up ?? '-'}</TableCell>
              <TableCell>{row.created_at.slice(0, 10)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
    </>
  );
};

export default ClaimsTable;