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
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { appealDaysLeft } from '../utils/appeal.ts'
import type { Claim } from '../types/claims.ts'
import { todayIso } from '../utils/format.ts'



type ClaimRowWithDaysLeft = Claim & {
  days_left: number | '-';
};

type ClaimsTableProps = {
  claims: Claim[];
  isLoading?: boolean;
  emptyMessage?: string;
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
}) => {
  const navigate = useNavigate();
  const location = useLocation();
  // Remember the list's filter so "Back to claims" on the detail page returns to it.
  const linkState = { listSearch: location.search };

  const rows: ClaimRowWithDaysLeft[] = useMemo(
    () =>
      claims
        .map((c): ClaimRowWithDaysLeft => ({
          ...c,
          days_left: c.denial_received_date ? appealDaysLeft(c.denial_received_date, todayIso()) : '-',
        }))
        // Least days left first; claims with no denial date (shown as "-") go last.
        .sort((a, b) => {
          if (a.days_left === '-') return b.days_left === '-' ? 0 : 1;
          if (b.days_left === '-') return -1;
          return a.days_left - b.days_left;
        }),
    [claims]
  );

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', py: 4 }}>
        <CircularProgress size={28} />
      </Box>
    );
  }

  if (!rows.length) {
    return (
      <Typography variant="body2" color="text.secondary">
        {emptyMessage}
      </Typography>
    );
  }

  return (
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
              <TableCell>{row.denial_reason ?? '-'}</TableCell>
              <TableCell>{row.next_follow_up ?? '-'}</TableCell>
              <TableCell>{row.created_at.slice(0, 10)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
};

export default ClaimsTable;