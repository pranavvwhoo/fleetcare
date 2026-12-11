import { useEffect, useMemo, useRef, useState } from 'react'
import {
  apiRequest,
  getSession,
  isSupabaseConfigured,
  onAuthStateChange,
  signIn,
  signOut,
} from './services/api'
import FleetIllustration from './components/FleetIllustration'
import Icon from './components/Icons'
import './App.css'

const resources = {
  vehicles: {
    title: 'Vehicles',
    subtitle: 'Keep every vehicle ready for the road.',
    icon: 'vehicles',
    endpoint: 'vehicles/',
    fields: [
      ['registration_number', 'Registration number', 'text'],
      ['make', 'Make', 'text'],
      ['model', 'Model', 'text'],
      ['year', 'Year', 'number'],
      ['vin', 'VIN (optional)', 'text'],
      ['odometer_km', 'Odometer (km)', 'number'],
      ['status', 'Status', 'select', ['active', 'inactive', 'retired']],
    ],
    columns: ['vehicle_code', 'registration_number', 'make', 'model', 'year', 'odometer_km', 'status'],
    filters: [
      { field: 'status', label: 'Vehicle status', options: [['active', 'Active'], ['inactive', 'Inactive'], ['retired', 'Retired']] },
    ],
  },
  drivers: {
    title: 'Drivers',
    subtitle: 'Manage your drivers and licence details.',
    icon: 'users',
    endpoint: 'drivers/',
    fields: [
      ['first_name', 'First name', 'text'],
      ['last_name', 'Last name', 'text'],
      ['email', 'Email', 'email'],
      ['phone', 'Phone', 'text'],
      ['licence_number', 'Licence number', 'text'],
      ['licence_expiry', 'Licence expiry', 'date'],
      ['is_active', 'Active', 'checkbox'],
    ],
    columns: ['first_name', 'last_name', 'licence_number', 'licence_expiry', 'is_active'],
    filters: [
      { field: 'is_active', label: 'Driver status', options: [['true', 'Active'], ['false', 'Inactive']] },
      { field: 'licence_expiry', label: 'Licence expires on', type: 'date' },
    ],
  },
  assignments: {
    title: 'Assignments',
    subtitle: 'See who is driving what, and when.',
    icon: 'assignments',
    endpoint: 'assignments/',
    fields: [
      ['vehicle', 'Vehicle (tracking ID)', 'vehicle'],
      ['driver', 'Driver', 'driver'],
      ['odometer_out_km', 'Odometer out (km)', 'number'],
      ['notes', 'Notes', 'textarea'],
    ],
    columns: ['vehicle_code', 'vehicle_registration', 'driver_name', 'started_at', 'ended_at', 'odometer_out_km', 'odometer_in_km'],
    filters: [
      { field: 'assignment_status', label: 'Assignment', options: [['active', 'Active'], ['ended', 'Ended']] },
    ],
  },
  'maintenance-requests': {
    title: 'Maintenance',
    subtitle: 'Move service requests smoothly from report to repair.',
    icon: 'maintenance',
    endpoint: 'maintenance-requests/',
    fields: [
      ['vehicle', 'Vehicle (tracking ID)', 'vehicle', { includeInactive: true }],
      ['title', 'Request title', 'text'],
      ['description', 'Description', 'textarea'],
      ['priority', 'Priority', 'select', ['low', 'normal', 'high', 'urgent']],
    ],
    columns: ['vehicle_code', 'title', 'priority', 'status', 'scheduled_at', 'mechanic_name', 'created_at'],
    filters: [
      { field: 'status', label: 'Request status', options: [['submitted', 'Submitted'], ['approved', 'Approved'], ['assigned', 'Assigned'], ['in_progress', 'In progress'], ['completed', 'Completed'], ['rejected', 'Rejected'], ['cancelled', 'Cancelled']] },
      { field: 'priority', label: 'Priority', options: [['low', 'Low'], ['normal', 'Normal'], ['high', 'High'], ['urgent', 'Urgent']] },
    ],
  },
  'maintenance-records': {
    title: 'Service history',
    subtitle: 'Completed maintenance and service records.',
    icon: 'history',
    endpoint: 'maintenance-records/',
    columns: ['request_id', 'completed_on', 'odometer_km', 'cost_amount', 'currency'],
    filters: [
      { field: 'completed_on', label: 'Completed on', type: 'date' },
    ],
  },
  'service-schedules': {
    title: 'Service schedules',
    subtitle: 'Plan upcoming work before it becomes downtime.',
    icon: 'calendar',
    endpoint: 'service-schedules/',
    release2: true,
    fields: [
      ['vehicle', 'Vehicle (tracking ID)', 'vehicle', { includeInactive: true }],
      ['service_type', 'Service type', 'text'],
      ['interval_km', 'Interval (km)', 'number'],
      ['interval_months', 'Interval (months)', 'number'],
      ['next_due_km', 'Next due (km)', 'number'],
      ['next_due_date', 'Next due date', 'date'],
      ['notes', 'Notes', 'textarea'],
    ],
    columns: ['vehicle_code', 'service_type', 'next_due_km', 'next_due_date', 'is_active'],
    filters: [
      { field: 'is_active', label: 'Schedule status', options: [['true', 'Active'], ['false', 'Inactive']] },
      { field: 'next_due_date', label: 'Due on', type: 'date' },
    ],
  },
  'fuel-records': {
    title: 'Fuel records',
    subtitle: 'Track usage and keep fuel costs visible.',
    icon: 'fuel',
    endpoint: 'fuel-records/',
    release2: true,
    fields: [
      ['vehicle', 'Vehicle (tracking ID)', 'vehicle', { includeInactive: true }],
      ['recorded_on', 'Date', 'date'],
      ['odometer_km', 'Odometer (km)', 'number'],
      ['quantity_litres', 'Quantity (litres)', 'number'],
      ['unit_price', 'Unit price', 'number'],
      ['currency', 'Currency (ISO code)', 'text'],
      ['fuel_type', 'Fuel type', 'text'],
    ],
    columns: ['vehicle_code', 'recorded_on', 'odometer_km', 'quantity_litres', 'unit_price', 'currency'],
    filters: [
      { field: 'recorded_on', label: 'Recorded on', type: 'date' },
    ],
  },
  expenses: {
    title: 'Expenses',
    subtitle: 'Understand every operating cost, by currency.',
    icon: 'receipt',
    endpoint: 'expenses/',
    release2: true,
    fields: [
      ['vehicle', 'Vehicle (tracking ID)', 'vehicle', { includeRetired: true }],
      ['incurred_on', 'Date', 'date'],
      ['category', 'Category', 'select', ['toll', 'parking', 'repair', 'insurance', 'other']],
      ['description', 'Description', 'text'],
      ['amount', 'Amount', 'number'],
      ['currency', 'Currency (ISO code)', 'text'],
    ],
    columns: ['vehicle_code', 'incurred_on', 'category', 'description', 'amount', 'currency'],
    filters: [
      { field: 'category', label: 'Expense category', options: [['toll', 'Toll'], ['parking', 'Parking'], ['repair', 'Repair'], ['insurance', 'Insurance'], ['other', 'Other']] },
      { field: 'incurred_on', label: 'Incurred on', type: 'date' },
    ],
  },
  users: {
    title: 'Team access',
    subtitle: 'Manage FleetCare accounts and role access.',
    icon: 'users',
    endpoint: 'users/',
    admin: true,
    fields: [
      ['email', 'Email', 'email'],
      ['first_name', 'First name', 'text'],
      ['last_name', 'Last name', 'text'],
      ['role', 'Role', 'select', ['admin', 'fleet_manager', 'mechanic', 'viewer']],
      ['password', 'Temporary password (12+ characters)', 'password'],
      ['is_active', 'Active', 'checkbox'],
    ],
    columns: ['email', 'first_name', 'last_name', 'role', 'is_active'],
    filters: [
      { field: 'role', label: 'Role', options: [['admin', 'Admin'], ['fleet_manager', 'Fleet manager'], ['mechanic', 'Mechanic'], ['viewer', 'Viewer']] },
      { field: 'is_active', label: 'Account status', options: [['true', 'Active'], ['false', 'Inactive']] },
    ],
  },
  'audit-logs': {
    title: 'Audit trail',
    subtitle: 'A clear history of important fleet changes.',
    icon: 'activity',
    endpoint: 'audit-logs/',
    admin: true,
    columns: ['created_at', 'actor_email', 'action', 'target_type', 'target_id', 'details'],
  },
}

const navigation = [
  { id: 'dashboard', label: 'Overview', icon: 'dashboard', group: 'Workspace' },
  { id: 'vehicles', label: 'Vehicles', icon: 'vehicles', group: 'Fleet' },
  { id: 'drivers', label: 'Drivers', icon: 'users', group: 'Fleet' },
  { id: 'assignments', label: 'Assignments', icon: 'assignments', group: 'Fleet' },
  { id: 'maintenance-requests', label: 'Maintenance', icon: 'maintenance', group: 'Fleet' },
  { id: 'maintenance-records', label: 'Service history', icon: 'history', group: 'Fleet' },
  { id: 'calendar', label: 'Maintenance calendar', icon: 'calendar', group: 'Planning', release2: true },
  { id: 'service-schedules', label: 'Schedules', icon: 'calendar', group: 'Planning', release2: true },
  { id: 'fuel-records', label: 'Fuel', icon: 'fuel', group: 'Planning', release2: true },
  { id: 'expenses', label: 'Expenses', icon: 'receipt', group: 'Planning', release2: true },
  { id: 'reports', label: 'Reports', icon: 'chart', group: 'Planning', release2: true },
  { id: 'users', label: 'Team access', icon: 'users', group: 'Admin', admin: true },
  { id: 'audit-logs', label: 'Audit trail', icon: 'activity', group: 'Admin', admin: true },
]

const numberFormat = new Intl.NumberFormat('en-IN')
const dateFormat = new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
const CALENDAR_TIME_ZONE = 'Asia/Kolkata'

function dateKeyInTimeZone(value) {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: CALENDAR_TIME_ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date(value))
  const values = Object.fromEntries(parts.map(({ type, value: part }) => [type, part]))
  return `${values.year}-${values.month}-${values.day}`
}

function calendarDays(monthKey) {
  const [year, month] = monthKey.split('-').map(Number)
  const firstDay = new Date(Date.UTC(year, month - 1, 1))
  const gridStart = Date.UTC(year, month - 1, 1 - firstDay.getUTCDay())
  return Array.from({ length: 42 }, (_, index) => new Date(gridStart + index * 86_400_000).toISOString().slice(0, 10))
}

function monthKeyInTimeZone(value = new Date()) {
  return dateKeyInTimeZone(value).slice(0, 7)
}

function formatMonth(monthKey) {
  const [year, month] = monthKey.split('-').map(Number)
  return new Intl.DateTimeFormat('en-IN', { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(Date.UTC(year, month - 1, 1)))
}

function formatCalendarDay(dayKey) {
  return new Intl.DateTimeFormat('en-IN', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' }).format(new Date(`${dayKey}T00:00:00Z`))
}

function formatAppointmentTime(value) {
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: CALENDAR_TIME_ZONE,
    hour: 'numeric',
    minute: '2-digit',
  }).format(new Date(value))
}

function dateTimeInputInTimeZone(value) {
  const parts = new Intl.DateTimeFormat('en-GB', {
    timeZone: CALENDAR_TIME_ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(new Date(value))
  const values = Object.fromEntries(parts.map(({ type, value: part }) => [type, part]))
  return `${values.year}-${values.month}-${values.day}T${values.hour}:${values.minute}`
}

function isAbort(error) {
  return error?.name === 'AbortError'
}

function initials(user) {
  const first = user?.first_name?.trim()?.[0]
  const last = user?.last_name?.trim()?.[0]
  return `${first ?? user?.email?.[0] ?? 'F'}${last ?? ''}`.toUpperCase()
}

function humanize(value) {
  return String(value ?? '').replaceAll('_', ' ')
}

function Brand({ compact = false }) {
  return (
    <div className={`brand-lockup ${compact ? 'brand-lockup-compact' : ''}`}>
      <div className="brand-mark"><span>F</span><i /></div>
      <div className="brand-copy">
        <strong>FleetCare</strong>
        <small>FLEET OPERATIONS</small>
      </div>
    </div>
  )
}

function Login({ onLogin, error, busy }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)

  function submit(event) {
    event.preventDefault()
    onLogin(email.trim(), password)
  }

  return (
    <main className="login-layout">
      <section className="login-visual">
        <Brand />
        <div className="login-story">
          <div className="hero-label"><span className="live-dot" /> THE FLEET, IN GOOD HANDS</div>
          <h1>Better journeys<br />start <em>behind the scenes.</em></h1>
          
        </div>
        <FleetIllustration className="login-art" />
        <div className="login-proof">
          <span><b>01</b> Know your fleet</span>
          <span><b>02</b> Stay road-ready</span>
          <span><b>03</b> Move with confidence</span>
        </div>
        <p className="login-legal">Vehicle Maintenance &amp; Fleet Management</p>
      </section>

      <section className="login-panel">
        <div className="login-panel-top">
          <span className="secure-label"><Icon name="shield" size={15} /> SECURE WORKSPACE</span>
          <span className="login-help">FleetCare · v1.0</span>
        </div>
        <div className="login-form-wrap">
          <p className="eyebrow">WELCOME BACK</p>
          <h2>Sign in to your<br />workspace.</h2>
          <p className="login-intro">Your next clear view of the fleet is just one sign-in away.</p>
          <form className="login-form" onSubmit={submit}>
            <label htmlFor="login-email">Work email</label>
            <div className="input-wrap">
              <Icon name="users" size={17} />
              <input
                autoComplete="username"
                id="login-email"
                onChange={(event) => setEmail(event.target.value)}
                placeholder="name@company.com"
                required
                type="email"
                value={email}
              />
            </div>
            <div className="password-label">
              <label htmlFor="login-password">Password</label>
            </div>
            <div className="input-wrap">
              <Icon name="shield" size={17} />
              <input
                autoComplete="current-password"
                id="login-password"
                onChange={(event) => setPassword(event.target.value)}
                placeholder="Enter your password"
                required
                type={showPassword ? 'text' : 'password'}
                value={password}
              />
              <button
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                className="password-toggle"
                onClick={() => setShowPassword((value) => !value)}
                type="button"
              >
                <Icon name={showPassword ? 'eyeOff' : 'eye'} size={17} />
              </button>
            </div>
            {error && <p className="form-error" role="alert">{error}</p>}
            <button className="primary-button login-submit" disabled={busy} type="submit">
              {busy ? <><span className="button-spinner" /> Connecting securely…</> : <>Enter FleetCare <Icon name="arrow" size={17} /></>}
            </button>
          </form>
          <div className="login-note"><span className="status-dot" /> Access is managed by your FleetCare administrator.</div>
        </div>
        <div className="login-panel-footer"><span>© FleetCare</span><span>Built for the road ahead <span className="footer-spark">✳</span></span></div>
      </section>
    </main>
  )
}

function LoadingState({ label = 'Loading fleet data' }) {
  return (
    <div aria-live="polite" className="loading-state" role="status">
      <div className="loader-scene">
        <div className="loader-orbit" />
        <div className="loader-wheel"><Icon name="vehicles" size={24} /></div>
        <span className="loader-spark loader-spark-one">✳</span>
        <span className="loader-spark loader-spark-two">✳</span>
      </div>
      <strong>{label}</strong>
      <span className="loading-subtitle">Getting things road-ready</span>
    </div>
  )
}

function DashboardSkeleton() {
  return (
    <div className="dashboard-skeleton" aria-label="Loading overview">
      <div className="skeleton skeleton-hero" />
      <div className="skeleton-metrics">{[0, 1, 2, 3].map((item) => <div className="skeleton skeleton-metric" key={item} />)}</div>
      <div className="skeleton-bottom">{[0, 1].map((item) => <div className="skeleton skeleton-panel" key={item} />)}</div>
    </div>
  )
}

function MetricCard({ label, value, note, icon, tone, index, onClick, destination }) {
  return (
    <button
      aria-label={`${label}: ${value}. Open ${destination}.`}
      className={`metric-card metric-${tone}`}
      onClick={onClick}
      style={{ '--card-index': index }}
      type="button"
    >
      <div className="metric-card-top">
        <span className="metric-icon"><Icon name={icon} size={19} /></span>
        <span className="metric-label">{label}</span>
        <span className="metric-more"><Icon name="arrow" size={15} /></span>
      </div>
      <strong className="metric-value">{numberFormat.format(value)}</strong>
      <div className="metric-card-foot"><span className="metric-pulse" />{note}</div>
    </button>
  )
}

function Dashboard({ summary, loading, onNavigate, onRefresh, error, user, updatedAt }) {
  if (!summary && loading) return <DashboardSkeleton />
  if (!summary) {
    return <ErrorPanel error={error || 'Fleet overview is not available right now.'} onRetry={onRefresh} />
  }

  const totalVehicles = summary.vehicles?.total ?? 0
  const activeVehicles = summary.vehicles?.active ?? 0
  const activePercent = totalVehicles ? Math.round((activeVehicles / totalVehicles) * 100) : 0
  const maintenanceOpen = summary.maintenance?.open ?? 0
  const attentionCount = summary.overdue_schedules ?? 0
  const greeting = new Date().getHours() < 12 ? 'Good morning' : new Date().getHours() < 17 ? 'Good afternoon' : 'Good evening'
  const dateLabel = dateFormat.format(new Date())
  const cards = [
    { label: 'Vehicles on fleet', value: totalVehicles, note: `${activeVehicles} currently active · view fleet`, icon: 'vehicles', tone: 'lime', page: 'vehicles' },
    { label: 'Open maintenance', value: maintenanceOpen, note: `${summary.maintenance?.in_progress ?? 0} in the workshop · view requests`, icon: 'maintenance', tone: 'peach', page: 'maintenance-requests' },
    { label: 'Overdue services', value: attentionCount, note: 'Review service schedules', icon: 'calendar', tone: 'blue', page: 'service-schedules' },
  ]
  const updatedLabel = updatedAt
    ? new Intl.DateTimeFormat('en-IN', { hour: 'numeric', minute: '2-digit' }).format(new Date(updatedAt))
    : ''

  return (
    <div className="overview-page">
      <div className="overview-heading">
        <div>
          <p className="eyebrow">YOUR FLEET, AT A GLANCE <span className="heading-date">/ {dateLabel}</span></p>
          <h1>{greeting}, {user?.first_name || humanize(user?.role || 'fleet manager')}.</h1>
          <p className="page-intro">A clearer view of your vehicles, service and team — all in one place.</p>
        </div>
        <button className="refresh-button" onClick={onRefresh} type="button"><Icon name="refresh" size={17} /> Refresh</button>
      </div>

      <section className="hero-banner">
        <div className="hero-copy">
          <div className="hero-label"><span className="live-dot" /> LIVE FLEET SNAPSHOT</div>
          <h2>Every mile,<br /><em>under control.</em></h2>
          <p>Keep your vehicles healthy, your people moving and your next service in sight.</p>
          <button className="hero-link" onClick={() => onNavigate('vehicles')} type="button">
            Explore your fleet <span><Icon name="arrow" size={17} /></span>
          </button>
          <div className="hero-statline">
            <span><b>{numberFormat.format(activeVehicles)}</b> active vehicles</span>
            <i />
            <span><b>{numberFormat.format(maintenanceOpen)}</b> open requests</span>
          </div>
        </div>
        <FleetIllustration className="dashboard-art" />
        <div className="hero-art-caption"><span className="caption-wheel"><Icon name="maintenance" size={14} /></span><span><b>Ready for the road</b><small>Your fleet, in rhythm</small></span><Icon className="caption-arrow" name="arrow" size={15} /></div>
      </section>

      {error && <div className="inline-notice" role="status">{error}</div>}

      <div className="section-heading">
        <div><p className="eyebrow">THE BIG PICTURE</p><h2>Fleet pulse</h2></div>
        <span className="live-caption"><span className="live-dot" /> Updated {updatedLabel || 'recently'} · select a metric to explore</span>
      </div>
      <section className="metrics-grid">
        {cards.map((card, index) => <MetricCard key={card.label} {...card} index={index} destination={card.page.replaceAll('-', ' ')} onClick={() => onNavigate(card.page)} />)}
      </section>

      <section className="dashboard-lower">
        <article className="panel-card health-panel">
          <div className="panel-heading">
            <div><p className="eyebrow">FLEET CONDITION</p><h2>Road-ready ratio</h2></div>
            <span className="panel-icon"><Icon name="activity" size={18} /></span>
          </div>
          <div className="health-content">
            <div className="health-ring" style={{ '--health-progress': `${activePercent}%` }}>
              <div><strong>{activePercent}<small>%</small></strong><span>active</span></div>
            </div>
            <div className="health-copy">
              <strong>{activeVehicles} of {totalVehicles} vehicles</strong>
              <p>{totalVehicles ? 'are marked active and ready for assignment.' : 'Add your first vehicle to start your fleet.'}</p>
              <button className="subtle-link" onClick={() => onNavigate('vehicles')} type="button">View vehicles <Icon name="arrow" size={15} /></button>
            </div>
          </div>
          <div className="health-track"><span style={{ width: `${activePercent}%` }} /></div>
          <div className="health-legend"><span><i className="legend-active" /> Active <b>{activeVehicles}</b></span><span><i className="legend-other" /> Other status <b>{Math.max(totalVehicles - activeVehicles, 0)}</b></span></div>
        </article>

        <article className="panel-card attention-panel">
          <div className="panel-heading">
            <div><p className="eyebrow">A LITTLE HEADS-UP</p><h2>Needs your attention</h2></div>
            <span className="attention-count">{numberFormat.format(attentionCount)} <small>items</small></span>
          </div>
          <button className="attention-row" onClick={() => onNavigate('service-schedules')} type="button">
            <span className="attention-icon attention-orange"><Icon name="calendar" size={18} /></span>
            <span className="attention-copy"><strong>Service check-ins</strong><small>Overdue maintenance schedules</small></span>
            <b>{summary.overdue_schedules ?? 0}</b><Icon className="attention-chevron" name="arrow" size={15} />
          </button>
          <button className="attention-row" onClick={() => onNavigate('maintenance-requests')} type="button">
            <span className="attention-icon attention-violet"><Icon name="maintenance" size={18} /></span>
            <span className="attention-copy"><strong>Open work orders</strong><small>Requests that still need attention</small></span>
            <b>{numberFormat.format(maintenanceOpen)}</b><Icon className="attention-chevron" name="arrow" size={15} />
          </button>
          <div className="attention-footer"><span className="status-dot" />{attentionCount ? 'A quick check now can prevent a last-minute scramble.' : 'Everything is up to date. Nice work.'}</div>
        </article>
      </section>

      <section className="quick-strip">
        <div><span className="quick-spark">✳</span><span><strong>Make the next move</strong><small>Jump back into your daily operations.</small></span></div>
        <div className="quick-actions">
          <button onClick={() => onNavigate('calendar')} type="button"><Icon name="calendar" size={17} /> Calendar</button>
          <button onClick={() => onNavigate('maintenance-requests')} type="button"><Icon name="maintenance" size={17} /> Maintenance</button>
          {user?.role !== 'mechanic' && <button onClick={() => onNavigate('service-schedules')} type="button"><Icon name="calendar" size={17} /> Schedules</button>}
          {user?.role !== 'mechanic' && <button onClick={() => onNavigate('reports')} type="button"><Icon name="chart" size={17} /> Reports</button>}
        </div>
      </section>
    </div>
  )
}

function ResourcePage({ page, items, user, search, onSearch, filters, onFilterChange, onCreate, onAction, busy, error, loading, onRetry, searchPending, listPage, listHasNext, onPageChange }) {
  const resource = resources[page]
  const canWrite = ['admin', 'fleet_manager'].includes(user.role) && resource.fields
  const visibleItems = Array.isArray(items) ? items : []

  return (
    <section className="resource-page">
      <div className="resource-heading">
        <div className="resource-title">
          <span className="resource-title-icon"><Icon name={resource.icon} size={23} /></span>
          <div><p className="eyebrow">{resource.admin ? 'ADMINISTRATION' : resource.release2 ? 'FLEET PLANNING' : 'FLEET OPERATIONS'}</p><h1>{resource.title}</h1><p>{resource.subtitle}</p></div>
        </div>
        {canWrite && <button className="primary-button add-button" onClick={onCreate} type="button"><Icon name="plus" size={17} /> Add {resource.title.replace(/s$/, '').toLowerCase()}</button>}
      </div>

      <div className="resource-toolbar">
        <div className="record-count"><strong>{numberFormat.format(visibleItems.length)}</strong> {visibleItems.length === 1 ? 'record' : 'records'} <span>in this view</span></div>
        <div className="resource-controls">
          {(resource.filters ?? []).map((filter) => (
            <label className="filter-control" key={filter.field}>
              <span>{filter.label}</span>
              {filter.type === 'date' ? (
                <input aria-label={filter.label} onChange={(event) => onFilterChange(filter.field, event.target.value)} type="date" value={filters[filter.field] ?? ''} />
              ) : (
                <select aria-label={filter.label} onChange={(event) => onFilterChange(filter.field, event.target.value)} value={filters[filter.field] ?? ''}>
                  <option value="">All</option>
                  {filter.options.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                </select>
              )}
            </label>
          ))}
          <label className="search-control">
            <Icon name="search" size={17} />
            <input onChange={(event) => onSearch(event.target.value)} placeholder={`Search ${resource.title.toLowerCase()}…`} type="search" value={search} />
            {searchPending && <span aria-label="Waiting to search" className="search-pending" />}
          </label>
        </div>
      </div>

      {error && <div className="inline-notice notice-error" role="alert"><span>{error}</span><button onClick={onRetry} type="button">Try again</button></div>}
      {loading && visibleItems.length > 0 && <div className="table-progress"><span /></div>}

      <div className={`table-card ${visibleItems.length ? 'table-card-populated' : ''}`}>
        {loading && !visibleItems.length ? <TableSkeleton /> : visibleItems.length ? (
          <div className="table-scroll">
            <table className={page === 'maintenance-requests' ? 'maintenance-table' : page === 'assignments' ? 'assignment-table' : page === 'service-schedules' ? 'service-schedules-table' : undefined}>
              <thead><tr>{resource.columns.map((column) => <th key={column}>{column === 'vehicle_code' ? 'Vehicle tracking ID' : column === 'mechanic_name' ? 'Mechanic name' : column.replaceAll('_', ' ')}</th>)}{page === 'assignments' || page === 'maintenance-requests' ? <th>Quick actions</th> : null}</tr></thead>
              <tbody>
                {visibleItems.map((item) => <tr key={item.id}>
                  {resource.columns.map((column) => <td key={column}>{renderCell(column, item[column], ['maintenance-requests', 'assignments', 'service-schedules'].includes(page))}</td>)}
                  {page === 'assignments' || page === 'maintenance-requests' ? <td><RowActions page={page} item={item} role={user.role} onAction={onAction} busy={busy} /></td> : null}
                </tr>)}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="empty-state">
            <div className="empty-art"><Icon name={resource.icon} size={31} /></div>
            <h2>{search ? 'Nothing matched that search' : `No ${resource.title.toLowerCase()} yet`}</h2>
            <p>{search ? 'Try another term or clear your search.' : 'When records are added, they’ll show up here.'}</p>
            {search && <button className="subtle-link" onClick={() => onSearch('')} type="button">Clear search <Icon name="close" size={14} /></button>}
          </div>
        )}
      </div>
      {(visibleItems.length > 0 || listPage > 1) && (
        <nav aria-label="Record pages" className="table-pagination">
          <span>Page {listPage} · {visibleItems.length} records shown</span>
          <div>
            <button disabled={listPage <= 1 || loading} onClick={() => onPageChange(listPage - 1)} type="button">Previous</button>
            <button disabled={!listHasNext || loading} onClick={() => onPageChange(listPage + 1)} type="button">Next</button>
          </div>
        </nav>
      )}
    </section>
  )
}

function TableSkeleton() {
  return (
    <div aria-label="Loading records" className="table-skeleton">
      <div className="skeleton-table-head">{[0, 1, 2, 3, 4].map((item) => <span className="skeleton" key={item} />)}</div>
      {[0, 1, 2, 3, 4].map((row) => <div className="skeleton-table-row" key={row}>{[0, 1, 2, 3, 4].map((cell) => <span className="skeleton" key={cell} />)}</div>)}
      <LoadingState label="Fetching records" />
    </div>
  )
}

function renderCell(column, value, compactTrackingId = false) {
  if (value === null || value === undefined || value === '') return <span className="cell-muted">—</span>
  if (compactTrackingId && column === 'vehicle_code') {
    const trackingId = String(value)
    const compactId = trackingId.length > 20
      ? `${trackingId.slice(0, 13)}…${trackingId.slice(-4)}`
      : trackingId
    return <strong aria-label={`Full vehicle tracking ID: ${trackingId}`} className="cell-primary" title={trackingId}>{compactId}</strong>
  }
  if (typeof value === 'boolean') return <span className={`boolean-chip ${value ? 'is-yes' : 'is-no'}`}><i />{value ? 'Active' : 'Inactive'}</span>
  if (['status', 'role'].includes(column)) {
    const tone = ['completed', 'active', 'admin', 'approved'].includes(String(value)) ? 'good' : ['urgent', 'rejected', 'retired', 'cancelled'].includes(String(value)) ? 'alert' : 'neutral'
    return <span className={`status-chip status-${tone}`}><i />{humanize(value)}</span>
  }
  if (['priority'].includes(column)) {
    return <span className={`priority-chip priority-${String(value).toLowerCase()}`}>{humanize(value)}</span>
  }
  if (typeof value === 'object') return <span className="cell-wrap">{JSON.stringify(value)}</span>
  if (typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return dateFormat.format(new Date(`${value}T00:00:00`))
  }
  if (column === 'scheduled_at' && typeof value === 'string') {
    const appointment = new Date(value)
    if (!Number.isNaN(appointment.getTime())) {
      const appointmentDate = new Intl.DateTimeFormat('en-IN', {
        timeZone: CALENDAR_TIME_ZONE,
        day: 'numeric',
        month: 'short',
        year: 'numeric',
      }).format(appointment)
      return `${appointmentDate} · ${formatAppointmentTime(appointment)} IST`
    }
  }
  if (typeof value === 'string' && ['created_at', 'updated_at', 'started_at', 'ended_at'].includes(column)) {
    const parsedDate = new Date(value)
    return Number.isNaN(parsedDate.getTime()) ? value : `${dateFormat.format(parsedDate)} · ${parsedDate.toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })}`
  }
  if (['registration_number', 'vehicle_code', 'vehicle_registration', 'driver_name', 'licence_number', 'reference'].includes(column)) return <strong className="cell-primary">{String(value)}</strong>
  return String(value)
}

function RowActions({ page, item, role, onAction, busy }) {
  if (page === 'assignments') {
    return !item.ended_at && ['admin', 'fleet_manager'].includes(role)
      ? <button className="row-action-button" disabled={busy} onClick={() => onAction(item, 'end')} type="button">End assignment <Icon name="arrow" size={14} /></button>
      : <span className="cell-muted">—</span>
  }
  if (page !== 'maintenance-requests') return null
  const actions = []
  if (['admin', 'fleet_manager'].includes(role)) {
    if (['submitted', 'approved', 'assigned'].includes(item.status)) {
      actions.push(['schedule', item.scheduled_at ? 'Reschedule' : 'Schedule'])
    }
    if (item.status === 'submitted') actions.push(['approve', 'Approve'], ['reject', 'Reject'])
    if (['submitted', 'approved', 'assigned'].includes(item.status)) actions.push(['cancel', 'Cancel'])
    if (item.status === 'approved') actions.push(['assign', 'Assign mechanic'])
  }
  if (role === 'mechanic' && item.status === 'assigned') actions.push(['start', 'Start work'])
  if ((role === 'mechanic' || ['admin', 'fleet_manager'].includes(role)) && item.status === 'in_progress') actions.push(['complete', 'Complete'])
  return actions.length ? <div className="row-actions">{actions.map(([key, label]) => <button key={key} className="row-action-button" disabled={busy} onClick={() => onAction(item, key)} type="button">{label}</button>)}</div> : <span className="cell-muted">—</span>
}

function relationLabel(kind, item) {
  if (kind === 'vehicle') {
    return `${item.vehicle_code} · ${item.registration_number} · ${item.make} ${item.model}`
  }
  if (kind === 'driver') return `${item.first_name} ${item.last_name} · ${item.licence_number}`
  return `${item.first_name} ${item.last_name} · ${item.email}`
}

function relationSearchValue(kind, item) {
  return kind === 'vehicle' ? item.vehicle_code : item.first_name || item.email
}

function SearchableRelationField({ name, label, kind, includeInactive = false, includeRetired = false, value, onChange }) {
  const [query, setQuery] = useState('')
  const [options, setOptions] = useState([])
  const [selected, setSelected] = useState(null)
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [retry, setRetry] = useState(0)
  const [highlighted, setHighlighted] = useState(0)
  const endpoint = kind === 'vehicle' ? 'vehicles/' : kind === 'driver' ? 'drivers/' : 'mechanics/'
  const selectedId = value === '' || value === null || value === undefined ? '' : String(value)
  const selectedLabel = selected && String(selected.id) === selectedId ? relationLabel(kind, selected) : ''
  const inputValue = open ? query : selectedLabel
  const listId = `relation-options-${name}`
  const helperText = kind === 'vehicle'
    ? includeRetired
      ? 'Choose any vehicle, including retired vehicles, for historical expenses.'
      : includeInactive
      ? 'Choose an active or inactive vehicle; retired vehicles are excluded.'
      : 'Choose an active vehicle by its generated tracking ID.'
    : kind === 'driver'
      ? 'Only active drivers with a current licence are shown.'
      : 'Only active mechanics are shown. Search by name or email.'

  useEffect(() => {
    if (!open) return undefined
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      const filters = kind === 'vehicle'
        ? (includeRetired ? {} : includeInactive ? { include_inactive: 'true' } : { status: 'active' })
        : kind === 'driver'
          ? { is_active: 'true' }
          : {}
      const params = new URLSearchParams({
        page_size: kind === 'mechanic' ? '20' : '100',
        ...filters,
      })
      if (query.trim()) params.set('search', query.trim())
      setLoading(true)
      setLoadError('')
      apiRequest(`${endpoint}?${params.toString()}`, { signal: controller.signal }).then((payload) => {
        if (controller.signal.aborted) return
        const rows = payload.results ?? payload
        const available = rows.filter((item) => {
          if (kind === 'vehicle') return includeRetired || (includeInactive ? item.status !== 'retired' : item.status === 'active')
          if (kind === 'mechanic') return true
          if (!item.is_active || !item.licence_expiry) return false
          const today = new Date()
          const localToday = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`
          return item.licence_expiry >= localToday
        })
        setOptions(available)
        setHighlighted(0)
      }).catch((requestError) => {
        if (!controller.signal.aborted && !isAbort(requestError)) setLoadError(requestError.message)
      }).finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    }, 320)
    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [endpoint, includeInactive, includeRetired, kind, open, query, retry])

  function choose(item) {
    setSelected(item)
    setQuery('')
    setOpen(false)
    setLoadError('')
    onChange(name, item.id)
  }

  function handleKeyDown(event) {
    if (event.key === 'Escape') {
      setOpen(false)
    } else if (event.key === 'ArrowDown') {
      event.preventDefault()
      setOpen(true)
      setHighlighted((index) => Math.min(index + 1, options.length - 1))
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      setHighlighted((index) => Math.max(index - 1, 0))
    } else if (event.key === 'Enter' && open && options[highlighted]) {
      event.preventDefault()
      choose(options[highlighted])
    }
  }

  return (
    <label className="form-field relation-field">
      {label}
      <div className="relation-picker" onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false)
      }}>
        <div className="relation-input-wrap">
          <Icon name={kind === 'vehicle' ? 'vehicles' : 'users'} size={16} />
          <input
            aria-activedescendant={open && options[highlighted] ? `${listId}-${options[highlighted].id}` : undefined}
            aria-autocomplete="list"
            aria-controls={open ? listId : undefined}
            aria-expanded={open}
            aria-haspopup="listbox"
            aria-required="true"
            autoComplete="off"
            id={`relation-${name}`}
            onChange={(event) => {
              setQuery(event.target.value)
              setSelected(null)
              setOptions([])
              setLoading(true)
              setOpen(true)
              onChange(name, '')
            }}
            onFocus={() => {
              setQuery(selected ? relationSearchValue(kind, selected) : '')
              setOptions([])
              setLoading(true)
              setOpen(true)
            }}
            onKeyDown={handleKeyDown}
            placeholder={kind === 'vehicle'
              ? 'Search tracking ID or registration'
              : kind === 'driver'
                ? 'Search driver name or licence'
                : 'Search mechanic name or email'}
            role="combobox"
            value={inputValue}
          />
          {loading && <span aria-label="Searching" className="search-pending" />}
        </div>
        {open && (
          <div className="relation-options" id={listId} role="listbox">
            {loadError ? (
              <div className="relation-message relation-error" role="alert">
                <span>{loadError}</span>
                <button onClick={() => setRetry((count) => count + 1)} type="button">Retry</button>
              </div>
            ) : loading && !options.length ? (
              <p className="relation-message">Finding eligible {kind === 'vehicle' ? 'vehicles' : kind === 'driver' ? 'drivers' : 'mechanics'}…</p>
            ) : options.length ? options.map((item, index) => (
              <div
                aria-selected={String(item.id) === selectedId}
                className={`relation-option ${index === highlighted ? 'highlighted' : ''}`}
                id={`${listId}-${item.id}`}
                key={item.id}
                onClick={() => choose(item)}
                onMouseDown={(event) => event.preventDefault()}
                onMouseEnter={() => setHighlighted(index)}
                role="option"
              >
                <strong>{kind === 'vehicle' ? item.vehicle_code : `${item.first_name} ${item.last_name}`.trim() || item.email}</strong>
                <span>{kind === 'vehicle'
                  ? `${item.registration_number} · ${item.make} ${item.model}`
                  : kind === 'driver'
                    ? `${item.licence_number} · licence valid until ${item.licence_expiry}`
                    : item.email}</span>
              </div>
            )) : (
              <p className="relation-message">No eligible {kind === 'vehicle' ? 'vehicles' : kind === 'driver' ? 'drivers' : 'mechanics'} found.</p>
            )}
          </div>
        )}
      </div>
      <small className="relation-hint">{helperText}</small>
    </label>
  )
}

function Field({ definition, value, onChange }) {
  const [name, label, type, options] = definition
  const optional = ['vin', 'email', 'phone', 'licence_expiry', 'interval_km', 'interval_months', 'next_due_km', 'next_due_date'].includes(name)
  if (type === 'vehicle' || type === 'driver') {
    return <SearchableRelationField includeInactive={options?.includeInactive === true} includeRetired={options?.includeRetired === true} kind={type} label={label} name={name} onChange={onChange} value={value} />
  }
  if (type === 'checkbox') {
    return <label className="check-field"><input checked={Boolean(value)} onChange={(event) => onChange(name, event.target.checked)} type="checkbox" /><span className="check-mark"><Icon name="check" size={12} /></span>{label}</label>
  }
  if (type === 'textarea') {
    return <label className="form-field">{label}<textarea onChange={(event) => onChange(name, event.target.value)} required={!optional} value={value ?? ''} /></label>
  }
  if (type === 'select') {
    return <label className="form-field">{label}<select onChange={(event) => onChange(name, event.target.value)} required value={value ?? ''}><option value="">Choose one…</option>{options.map((option) => <option key={option} value={option}>{humanize(option)}</option>)}</select></label>
  }
  return (
    <label className="form-field">
      {label}
      <input
        max={type === 'number' && name === 'year' ? new Date().getFullYear() + 1 : undefined}
        min={type === 'number' ? '0' : undefined}
        onChange={(event) => onChange(name, event.target.value)}
        required={!optional}
        step={name === 'unit_price' ? '0.0001' : name === 'quantity_litres' ? '0.001' : name === 'amount' ? '0.01' : undefined}
        type={type}
        value={value ?? ''}
      />
    </label>
  )
}

function RecordDialog({ page, onClose, onSubmit, busy, error }) {
  const resource = resources[page]
  const initial = useMemo(() => Object.fromEntries((resource.fields ?? []).map(([name, , type]) => [name, type === 'checkbox' ? true : ''])), [resource])
  const [values, setValues] = useState(initial)
  const [validationError, setValidationError] = useState('')
  const setField = (name, value) => {
    setValues((current) => ({ ...current, [name]: value }))
    setValidationError('')
  }
  const submit = (event) => {
    event.preventDefault()
    const body = { ...values }
    for (const [name, , type] of resource.fields) {
      if (['number', 'vehicle', 'driver'].includes(type) && body[name] !== '') body[name] = Number(body[name])
      if (['vehicle', 'driver'].includes(type) && !body[name]) {
        setValidationError(`Choose a ${type} from the searchable results.`)
        return
      }
      if (body[name] === '' || body[name] === undefined) delete body[name]
    }
    setValidationError('')
    onSubmit(body)
  }

  return (
    <DialogFrame eyebrow="ADD TO YOUR FLEET" title={`New ${resource.title.toLowerCase()}`} onClose={onClose}>
      <form className="record-form" onSubmit={submit}>
        <div className="form-grid">{resource.fields.map((field) => <Field key={field[0]} definition={field} value={values[field[0]]} onChange={setField} />)}</div>
        {(validationError || error) && <p className="form-error" role="alert">{validationError || error}</p>}
        <div className="dialog-actions"><button className="secondary-button" onClick={onClose} type="button">Cancel</button><button className="primary-button" disabled={busy} type="submit">{busy ? <><span className="button-spinner" /> Saving…</> : <><Icon name="check" size={16} /> Save record</>}</button></div>
      </form>
    </DialogFrame>
  )
}

function ActionDialog({ action, onClose, onSubmit, busy, error }) {
  const [values, setValues] = useState(() => {
    if (action.action === 'schedule') {
      return { scheduled_at: action.item.scheduled_at ? dateTimeInputInTimeZone(action.item.scheduled_at) : '' }
    }
    if (action.action === 'complete') return { service_details: '', cost_amount: '', currency: 'INR', odometer_km: '', completed_on: new Date().toISOString().slice(0, 10) }
    if (action.action === 'end') return { odometer_in_km: '' }
    return { [action.action === 'assign' ? 'assigned_mechanic' : 'reason']: '' }
  })
  const [validationError, setValidationError] = useState('')
  const actionMeta = {
    assign: { title: 'Assign a mechanic', label: 'Select an active mechanic' },
    schedule: { title: 'Schedule maintenance', label: `Appointment time (${CALENDAR_TIME_ZONE})` },
    reject: { title: 'Reject maintenance request', label: 'Reason for rejection' },
    cancel: { title: 'Cancel maintenance request', label: 'Reason for cancellation' },
    end: { title: 'Close this assignment', label: 'Odometer at return (km)' },
    complete: { title: 'Complete service', label: 'Record service details' },
  }[action.action]

  function submit(event) {
    event.preventDefault()
    const body = { ...values }
    if (action.action === 'end') body.odometer_in_km = Number(body.odometer_in_km)
    if (action.action === 'complete') body.odometer_km = Number(body.odometer_km)
    if (action.action === 'assign' && !body.assigned_mechanic) {
      setValidationError('Choose an active mechanic from the search results.')
      return
    }
    if (action.action === 'schedule') {
      const appointment = new Date(`${body.scheduled_at}:00+05:30`)
      if (!body.scheduled_at || Number.isNaN(appointment.getTime())) {
        setValidationError('Choose a valid appointment date and time.')
        return
      }
      body.scheduled_at = appointment.toISOString()
    }
    setValidationError('')
    onSubmit(body)
  }

  return (
    <DialogFrame eyebrow="WORKFLOW UPDATE" title={actionMeta.title} onClose={onClose}>
      <form className="record-form" onSubmit={submit}>
        {action.action === 'schedule' ? (
          <label className="form-field">{actionMeta.label}<input min={dateTimeInputInTimeZone(new Date())} onChange={(event) => setValues({ scheduled_at: event.target.value })} required type="datetime-local" value={values.scheduled_at} /><small>Appointments are stored and displayed in India Standard Time.</small></label>
        ) : action.action === 'complete' ? (
          <div className="form-grid">
            <label className="form-field form-field-wide">Service details<textarea onChange={(event) => setValues((current) => ({ ...current, service_details: event.target.value }))} required value={values.service_details} /></label>
            <label className="form-field">Service cost<input min="0.01" onChange={(event) => setValues((current) => ({ ...current, cost_amount: event.target.value }))} required step="0.01" type="number" value={values.cost_amount} /></label>
            <label className="form-field">Currency<input maxLength="3" onChange={(event) => setValues((current) => ({ ...current, currency: event.target.value.toUpperCase() }))} required value={values.currency} /></label>
            <label className="form-field">Odometer (km)<input min="0" onChange={(event) => setValues((current) => ({ ...current, odometer_km: event.target.value }))} required type="number" value={values.odometer_km} /></label>
            <label className="form-field">Completion date<input onChange={(event) => setValues((current) => ({ ...current, completed_on: event.target.value }))} required type="date" value={values.completed_on} /></label>
          </div>
        ) : action.action === 'assign' ? (
          <SearchableRelationField
            kind="mechanic"
            label={actionMeta.label}
            name="assigned_mechanic"
            onChange={(name, value) => setValues((current) => ({ ...current, [name]: value }))}
            value={values.assigned_mechanic}
          />
        ) : (
          <label className="form-field">{actionMeta.label}{action.action === 'reject' || action.action === 'cancel' ? <textarea onChange={(event) => setValues({ reason: event.target.value })} required value={values.reason} /> : <input min="0" onChange={(event) => setValues({ odometer_in_km: event.target.value })} required type="number" value={values.odometer_in_km} />}</label>
        )}
        {(validationError || error) && <p className="form-error" role="alert">{validationError || error}</p>}
        <div className="dialog-actions"><button className="secondary-button" onClick={onClose} type="button">Go back</button><button className="primary-button" disabled={busy} type="submit">{busy ? <><span className="button-spinner" /> Updating…</> : 'Confirm update'}</button></div>
      </form>
    </DialogFrame>
  )
}

function DialogFrame({ eyebrow, title, onClose, children }) {
  useEffect(() => {
    function onKeyDown(event) {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  return (
    <div className="dialog-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}>
      <section aria-labelledby="dialog-title" aria-modal="true" className="dialog-card" role="dialog">
        <div className="dialog-heading">
          <div><p className="eyebrow">{eyebrow}</p><h2 id="dialog-title">{title}</h2></div>
          <button aria-label="Close dialog" className="close-button" onClick={onClose} type="button"><Icon name="close" size={19} /></button>
        </div>
        {children}
      </section>
    </div>
  )
}

function CalendarPage({ onNavigate }) {
  const [monthKey, setMonthKey] = useState(() => monthKeyInTimeZone())
  const [events, setEvents] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  const days = useMemo(() => calendarDays(monthKey), [monthKey])
  const todayKey = dateKeyInTimeZone(new Date())
  const eventsByDay = useMemo(() => events.reduce((groups, event) => {
    if (!event.starts_at) return groups
    const day = event.all_day ? event.starts_at : dateKeyInTimeZone(event.starts_at)
    groups[day] = [...(groups[day] ?? []), event]
    return groups
  }, {}), [events])
  const agenda = useMemo(() => days
    .filter((day) => day.slice(0, 7) === monthKey)
    .flatMap((day) => eventsByDay[day] ?? [])
    .sort((left, right) => left.starts_at.localeCompare(right.starts_at)), [days, eventsByDay, monthKey])

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError('')
    setEvents([])
    apiRequest(`maintenance-calendar/events/?start=${days[0]}&end=${days[days.length - 1]}`, { signal: controller.signal })
      .then((payload) => {
        if (!controller.signal.aborted) setEvents(payload.events ?? [])
      })
      .catch((requestError) => {
        if (!controller.signal.aborted && !isAbort(requestError)) setError(requestError.message)
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [days, retry])

  function shiftMonth(amount) {
    const [year, month] = monthKey.split('-').map(Number)
    const next = new Date(Date.UTC(year, month - 1 + amount, 1))
    setMonthKey(`${next.getUTCFullYear()}-${String(next.getUTCMonth() + 1).padStart(2, '0')}`)
  }

  function eventDay(event) {
    return event.all_day ? event.starts_at : dateKeyInTimeZone(event.starts_at)
  }

  function openEvent(event) {
    onNavigate(event.kind === 'service_due' ? 'service-schedules' : 'maintenance-requests')
  }

  return (
    <section className="calendar-page">
      <div className="resource-heading">
        <div className="resource-title"><span className="resource-title-icon"><Icon name="calendar" size={23} /></span><div><p className="eyebrow">PLAN THE WORK, KEEP FLEET MOVING</p><h1>Maintenance calendar</h1><p>Appointments in IST, alongside upcoming service due dates.</p></div></div>
        <button className="primary-button add-button" onClick={() => onNavigate('maintenance-requests')} type="button"><Icon name="maintenance" size={17} /> View requests</button>
      </div>
      {error && <div className="inline-notice notice-error" role="alert"><span>{error}</span><button onClick={() => setRetry((value) => value + 1)} type="button">Try again</button></div>}
      <div className="calendar-layout">
        <section aria-label={`Maintenance calendar for ${formatMonth(monthKey)}`} className="calendar-board">
          <div className="calendar-toolbar">
            <div><p className="eyebrow">MONTH VIEW</p><h2>{formatMonth(monthKey)}</h2></div>
            <div className="calendar-controls">
              <button aria-label="Previous month" onClick={() => shiftMonth(-1)} type="button">‹</button>
              <button onClick={() => setMonthKey(monthKeyInTimeZone())} type="button">Today</button>
              <button aria-label="Next month" onClick={() => shiftMonth(1)} type="button">›</button>
            </div>
          </div>
          <div className="calendar-weekdays">{['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map((day) => <span key={day}>{day}</span>)}</div>
          <div className="calendar-grid">
            {days.map((day) => {
              const inMonth = day.slice(0, 7) === monthKey
              const dayEvents = eventsByDay[day] ?? []
              return (
                <div className={`calendar-day ${inMonth ? '' : 'calendar-day-muted'} ${day === todayKey ? 'calendar-day-today' : ''}`} key={day}>
                  <span className="calendar-day-number">{Number(day.slice(-2))}</span>
                  <div className="calendar-day-events">
                    {dayEvents.slice(0, 3).map((event) => (
                      <button className={`calendar-event calendar-event-${event.kind}`} key={event.id} onClick={() => openEvent(event)} title={`${event.title} · ${event.vehicle_label}`} type="button">
                        <small>{event.all_day ? 'Due' : formatAppointmentTime(event.starts_at)}</small>
                        <span>{event.title}</span>
                        <em>{event.vehicle_label}</em>
                      </button>
                    ))}
                    {dayEvents.length > 3 && <span className="calendar-more">+{dayEvents.length - 3} more</span>}
                  </div>
                </div>
              )
            })}
          </div>
          {loading && <div className="calendar-loading"><span className="search-pending" /> Updating calendar…</div>}
        </section>
        <aside className="calendar-agenda">
          <div className="calendar-agenda-heading"><p className="eyebrow">IN THIS MONTH</p><h2>Service agenda</h2><span>{agenda.length} events</span></div>
          {agenda.length ? (
            <div className="calendar-agenda-list">
              {agenda.map((event) => (
                <button className="agenda-event" key={event.id} onClick={() => openEvent(event)} type="button">
                  <span className={`agenda-event-icon agenda-event-${event.kind}`}><Icon name={event.kind === 'service_due' ? 'calendar' : 'maintenance'} size={17} /></span>
                  <span className="agenda-event-copy"><strong>{event.title}</strong><small>{event.vehicle_label}</small><small>{formatCalendarDay(eventDay(event))} · {event.all_day ? 'All day' : formatAppointmentTime(event.starts_at)}</small></span>
                  <Icon className="agenda-arrow" name="arrow" size={14} />
                </button>
              ))}
            </div>
          ) : loading ? (
            <div className="calendar-empty"><span className="search-pending" /><p>Finding scheduled work…</p></div>
          ) : (
            <div className="calendar-empty"><span className="empty-art"><Icon name="calendar" size={24} /></span><strong>No service events this month</strong><p>Schedule an appointment from a maintenance request or add a service schedule.</p></div>
          )}
          <div className="calendar-legend"><span><i className="legend-appointment" /> Appointment</span><span><i className="legend-due" /> Service due date</span></div>
        </aside>
      </div>
    </section>
  )
}

function Reports({ report, error, loading, onRetry }) {
  if (loading && !report) return <div className="reports-skeleton">{[0, 1, 2, 3, 4].map((item) => <div className="skeleton skeleton-report" key={item} />)}</div>
  if (error && !report) return <ErrorPanel error={error} onRetry={onRetry} />
  const data = report ?? {}
  const maintenance = data.maintenance ?? { total_requests: 0, by_status: [], completed_costs: [] }
  const fleet = data.fleet ?? { vehicles: {}, assignments: {} }
  const compliance = data.compliance ?? {}
  const statusRows = maintenance.by_status ?? []
  const maxStatusCount = Math.max(1, ...statusRows.map((row) => row.count))
  const activeVehicleCount = fleet.vehicles?.active ?? 0
  const activeAssignmentCount = fleet.assignments?.active ?? 0
  const utilizationRate = activeVehicleCount
    ? Math.round((activeAssignmentCount / activeVehicleCount) * 100)
    : 0

  return (
    <section className="reports-page">
      <div className="resource-heading">
        <div className="resource-title"><span className="resource-title-icon"><Icon name="chart" size={23} /></span><div><p className="eyebrow">FLEET INSIGHTS</p><h1>Fleet reports</h1><p>Operating costs, maintenance, utilization, fuel and compliance in one view.</p></div></div>
        {loading && <span className="subtle-loading"><span className="search-pending" /> Refreshing</span>}
      </div>
      {error && <div className="inline-notice notice-error" role="alert">{error}</div>}
      <div className="report-grid">
        <article className="report-card report-card-detail" style={{ '--report-index': 0 }}>
          <div className="report-card-top"><span className="report-icon"><Icon name="receipt" size={19} /></span><span className="report-period">ALL TIME</span></div>
          <h2>Operating costs</h2><p>Currency totals stay separate.</p>
          <div className="report-value-list">{(data.costs ?? []).length ? data.costs.map((row) => <div className="report-value-row" key={row.currency}><span>{row.currency}</span><strong>{Number(row.total).toLocaleString('en-IN', { maximumFractionDigits: 2 })}</strong></div>) : <span className="report-no-data">No costs recorded yet.</span>}</div>
        </article>
        <article className="report-card report-card-detail" style={{ '--report-index': 1 }}>
          <div className="report-card-top"><span className="report-icon report-icon-1"><Icon name="maintenance" size={19} /></span><span className="report-period">ALL TIME</span></div>
          <h2>Maintenance activity</h2><p>{numberFormat.format(maintenance.total_requests ?? 0)} requests · completed service costs by currency</p>
          <div className="report-bars">{statusRows.map((row) => <div className="report-status-row" key={row.status}><span>{humanize(row.status)}</span><b>{numberFormat.format(row.count)}</b><i><em style={{ width: `${Math.max(3, (row.count / maxStatusCount) * 100)}%` }} /></i></div>)}</div>
          {(maintenance.completed_costs ?? []).map((row) => <div className="report-value-row report-maintenance-total" key={row.currency}><span>Completed · {row.currency}</span><strong>{Number(row.total).toLocaleString('en-IN', { maximumFractionDigits: 2 })}</strong></div>)}
        </article>
        <article className="report-card report-card-detail" style={{ '--report-index': 2 }}>
          <div className="report-card-top"><span className="report-icon report-icon-2"><Icon name="vehicles" size={19} /></span><span className="report-period">FLEET</span></div>
          <h2>Fleet utilization</h2><p>Vehicles and assignment activity</p>
          <div className="report-stat-pair"><div><strong>{numberFormat.format(activeAssignmentCount)}</strong><span>active assignments</span></div><div><strong>{utilizationRate}%</strong><span>active fleet utilization</span></div></div>
          <div className="report-value-list"><div className="report-value-row"><span>Total vehicles</span><strong>{numberFormat.format(fleet.vehicles?.total ?? 0)}</strong></div><div className="report-value-row"><span>Assignment history</span><strong>{numberFormat.format(fleet.assignments?.total ?? 0)}</strong></div><div className="report-value-row"><span>Started / ended in period</span><strong>{numberFormat.format(fleet.assignments?.started_in_period ?? 0)} / {numberFormat.format(fleet.assignments?.ended_in_period ?? 0)}</strong></div></div>
        </article>
        <article className="report-card report-card-detail" style={{ '--report-index': 3 }}>
          <div className="report-card-top"><span className="report-icon report-icon-1"><Icon name="fuel" size={19} /></span><span className="report-period">FUEL</span></div>
          <h2>Fuel usage</h2><p>Volume and spend grouped by currency.</p>
          <div className="report-value-list">{(data.fuel ?? []).length ? data.fuel.map((row) => <div className="report-fuel-row" key={row.currency}><span><strong>{row.currency}</strong><small>{Number(row.litres).toLocaleString('en-IN', { maximumFractionDigits: 3 })} L · {row.fill_count} fills</small></span><b>{Number(row.total).toLocaleString('en-IN', { maximumFractionDigits: 2 })}</b></div>) : <span className="report-no-data">No fuel purchases recorded yet.</span>}</div>
        </article>
        <article className="report-card report-card-detail" style={{ '--report-index': 4 }}>
          <div className="report-card-top"><span className="report-icon report-icon-2"><Icon name="calendar" size={19} /></span><span className="report-period">NEXT 30 DAYS</span></div>
          <h2>Service compliance</h2><p>Due dates and odometer thresholds.</p>
          <div className="compliance-grid">
            <div><strong>{numberFormat.format(compliance.overdue_schedules ?? 0)}</strong><span>Overdue services</span></div>
            <div><strong>{numberFormat.format(compliance.due_soon_schedules ?? 0)}</strong><span>Services due soon</span></div>
          </div>
        </article>
      </div>
    </section>
  )
}

function ErrorPanel({ error, onRetry }) {
  return (
    <div className="error-panel" role="alert">
      <span className="error-icon"><Icon name="activity" size={20} /></span>
      <div><strong>We couldn’t refresh this view.</strong><p>{error}</p></div>
      <button className="secondary-button" onClick={onRetry} type="button"><Icon name="refresh" size={15} /> Try again</button>
    </div>
  )
}

function AuthRetry({ error, onRetry, onSignOut, loading }) {
  return (
    <main className="auth-retry">
      <div className="auth-retry-card">
        <Brand />
        <span className="auth-retry-icon"><Icon name="activity" size={25} /></span>
        <p className="eyebrow">TEMPORARY CONNECTION ISSUE</p>
        <h1>Almost there.</h1>
        <p>{error}</p>
        <div className="auth-retry-actions"><button className="primary-button" disabled={loading} onClick={onRetry} type="button">{loading ? <><span className="button-spinner" /> Reconnecting…</> : <><Icon name="refresh" size={16} /> Try again</>}</button><button className="text-button" onClick={onSignOut} type="button">Back to sign in</button></div>
      </div>
    </main>
  )
}

function App() {
  const [token, setToken] = useState('')
  const [user, setUser] = useState(null)
  const [page, setPage] = useState('dashboard')
  const [items, setItems] = useState([])
  const [summary, setSummary] = useState(null)
  const [report, setReport] = useState(null)
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [filtersByPage, setFiltersByPage] = useState({})
  const [listPage, setListPage] = useState(1)
  const [listHasNext, setListHasNext] = useState(false)
  const [dashboardUpdatedAt, setDashboardUpdatedAt] = useState(null)
  const [recordDialog, setRecordDialog] = useState(false)
  const [actionDialog, setActionDialog] = useState(null)
  const [error, setError] = useState('')
  const [loginError, setLoginError] = useState('')
  const [userError, setUserError] = useState('')
  const [busy, setBusy] = useState(false)
  const [authLoading, setAuthLoading] = useState(true)
  const [userLoading, setUserLoading] = useState(false)
  const [dataLoading, setDataLoading] = useState(true)
  const [reload, setReload] = useState(0)
  const [authReload, setAuthReload] = useState(0)
  const cache = useRef(new Map())
  const forceFetch = useRef(false)
  const activeFilters = filtersByPage[page] ?? {}
  const activeFilterKey = JSON.stringify(activeFilters)

  const visibleNavigation = useMemo(() => navigation.filter((item) => {
    if (item.admin && user?.role !== 'admin') return false
    if (user?.role === 'mechanic' && !['dashboard', 'maintenance-requests', 'maintenance-records', 'calendar'].includes(item.id)) return false
    return true
  }), [user])

  useEffect(() => {
    if (!isSupabaseConfigured) {
      setLoginError('Set VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY in the root .env file.')
      setAuthLoading(false)
      return undefined
    }
    let active = true
    const unsubscribe = onAuthStateChange((session) => {
      if (!active) return
      setToken(session?.access_token ?? '')
      setAuthLoading(false)
    })
    getSession().then((session) => {
      if (active) {
        setToken(session?.access_token ?? '')
        setAuthLoading(false)
      }
    }).catch((sessionError) => {
      if (active) {
        setLoginError(sessionError.message)
        setAuthLoading(false)
      }
    })
    return () => {
      active = false
      unsubscribe()
    }
  }, [])

  useEffect(() => {
    cache.current.clear()
    setUserError('')
    if (!token) {
      setUser(null)
      setUserLoading(false)
      return undefined
    }
    const controller = new AbortController()
    setUserLoading(true)
    apiRequest('users/me/', { signal: controller.signal }).then((profile) => {
      setUser(profile)
      setUserError('')
    }).catch((requestError) => {
      if (isAbort(requestError)) return
      setUserError(requestError.message)
      if (requestError.status === 401) {
        signOut().catch((signOutError) => setLoginError(signOutError.message))
        setToken('')
      }
    }).finally(() => {
      if (!controller.signal.aborted) setUserLoading(false)
    })
    return () => controller.abort()
  }, [token, authReload])

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(search.trim())
      setListPage(1)
    }, 320)
    return () => window.clearTimeout(timer)
  }, [search])

  useEffect(() => {
    if (!token || !user) return undefined
    if (page === 'calendar') {
      setDataLoading(false)
      return undefined
    }
    const controller = new AbortController()
    const query = page in resources ? debouncedSearch : ''
    const filterValues = JSON.parse(activeFilterKey)
    const key = `${page}:${query.toLowerCase()}:${page in resources ? listPage : 1}:${activeFilterKey}`
    const cached = cache.current.get(key)
    const shouldForceFetch = forceFetch.current
    forceFetch.current = false
    const isFresh = cached && Date.now() - cached.time < 20_000
    if (cached) {
      if (page === 'dashboard') setSummary(cached.data)
      else if (page === 'reports') setReport(cached.data)
      else setItems(cached.data)
      if (page === 'dashboard') setDashboardUpdatedAt(cached.time)
      if (page in resources) setListHasNext(Boolean(cached.next))
    } else if (page === 'dashboard') {
      setSummary(null)
    } else if (page === 'reports') {
      setReport(null)
    } else {
      setItems([])
      setListHasNext(false)
    }
    if (isFresh && !shouldForceFetch) {
      setDataLoading(false)
      setError('')
      return () => controller.abort()
    }
    setDataLoading(true)
    setError('')
    const requestPath = page === 'dashboard'
      ? 'dashboard/summary/'
      : page === 'reports'
        ? 'reports/overview/'
        : `${resources[page].endpoint}?${new URLSearchParams({
            page: String(listPage),
            page_size: '25',
            ...(query ? { search: query } : {}),
            ...Object.fromEntries(Object.entries(filterValues).filter(([, value]) => value !== '')),
          }).toString()}`
    apiRequest(requestPath, { signal: controller.signal }).then((payload) => {
      if (controller.signal.aborted) return
      const data = page === 'dashboard' || page === 'reports' ? payload : payload.results ?? payload
      const fetchedAt = Date.now()
      cache.current.set(key, { data, time: fetchedAt, next: payload.next })
      if (page === 'dashboard') setSummary(data)
      else if (page === 'reports') setReport(data)
      else setItems(data)
      if (page === 'dashboard') setDashboardUpdatedAt(fetchedAt)
      if (page in resources) setListHasNext(Boolean(payload.next))
    }).catch((requestError) => {
      if (!controller.signal.aborted && !isAbort(requestError)) setError(requestError.message)
    }).finally(() => {
      if (!controller.signal.aborted) setDataLoading(false)
    })
    return () => controller.abort()
  }, [token, user, page, debouncedSearch, activeFilterKey, listPage, reload])

  function updateListFilter(field, value) {
    setFiltersByPage((current) => ({
      ...current,
      [page]: { ...current[page], [field]: value },
    }))
    setListPage(1)
  }

  function refreshData() {
    cache.current.clear()
    forceFetch.current = true
    setReload((count) => count + 1)
  }

  function navigateTo(nextPage) {
    setPage(nextPage)
    setSearch('')
    setDebouncedSearch('')
    setListPage(1)
    setError('')
  }

  async function login(email, password) {
    setBusy(true)
    setLoginError('')
    try {
      const session = await signIn(email, password)
      setToken(session?.access_token ?? '')
    } catch (requestError) {
      setLoginError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  async function createRecord(body) {
    setBusy(true)
    setError('')
    try {
      await apiRequest(resources[page].endpoint, { method: 'POST', body })
      setRecordDialog(false)
      refreshData()
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  function runAction(item, action) {
    if (['assign', 'reject', 'cancel', 'end', 'complete', 'schedule'].includes(action)) {
      setActionDialog({ item, action })
      return
    }
    submitAction({ item, action }, {})
  }

  async function submitAction(actionData, body) {
    setBusy(true)
    setError('')
    try {
      await apiRequest(`${resources[page].endpoint}${actionData.item.id}/${actionData.action}/`, { method: 'POST', body })
      setActionDialog(null)
      refreshData()
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setBusy(false)
    }
  }

  async function logout() {
    try {
      await signOut()
      cache.current.clear()
      setToken('')
      setUser(null)
      setSummary(null)
      setReport(null)
      setItems([])
      setPage('dashboard')
      setSearch('')
      setError('')
    } catch (requestError) {
      setError(requestError.message)
    }
  }

  if (authLoading) return <main className="boot-screen"><LoadingState label="Starting FleetCare" /></main>
  if (!token) return <Login onLogin={login} error={loginError} busy={busy} />
  if (userLoading && !user) return <main className="boot-screen"><LoadingState label="Connecting your workspace" /></main>
  if (!user && userError) return <AuthRetry error={userError} loading={userLoading} onRetry={() => setAuthReload((count) => count + 1)} onSignOut={logout} />
  if (!user) return <main className="boot-screen"><LoadingState label="Preparing your workspace" /></main>

  const activeNav = navigation.find((item) => item.id === page)
  const groups = [...new Set(visibleNavigation.map((item) => item.group))]

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Brand />
        <div className="workspace-switcher">
          <span className="workspace-avatar">FC</span>
          <span><strong>Fleet operations</strong><small>Workspace <i /></small></span>
          <span className="switch-chevron">⌄</span>
        </div>
        <nav aria-label="Main navigation" className="side-nav">
          {groups.map((group) => (
            <div className="nav-group" key={group}>
              <p className="nav-caption">{group}</p>
              {visibleNavigation.filter((item) => item.group === group).map((item) => (
                <button aria-current={page === item.id ? 'page' : undefined} className={`nav-item ${page === item.id ? 'selected' : ''}`} key={item.id} onClick={() => navigateTo(item.id)} type="button">
                  <Icon className="nav-icon" name={item.icon} size={18} />
                  <span>{item.label}</span>
                  {item.id === 'maintenance-requests' && summary?.maintenance?.open > 0 && <b className="nav-count">{summary.maintenance.open}</b>}
                </button>
              ))}
            </div>
          ))}
        </nav>
        <div className="sidebar-help">
          <div className="help-orbit"><Icon name="maintenance" size={20} /></div>
          <strong>Need a hand?</strong>
          <span>Your fleet tools are right here.</span>
          <button onClick={() => navigateTo('maintenance-requests')} type="button">View maintenance <Icon name="arrow" size={14} /></button>
        </div>
        <div className="sidebar-footer">
          <div className="user-avatar">{initials(user)}</div>
          <div className="user-summary"><strong>{user.first_name ? `${user.first_name} ${user.last_name ?? ''}` : user.email}</strong><span>{humanize(user.role)}</span></div>
          <button aria-label="Sign out" className="logout-button" onClick={logout} title="Sign out" type="button"><Icon name="signout" size={18} /></button>
        </div>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <div className="topbar-crumb"><span>FleetCare</span><i>/</i><strong>{activeNav?.label ?? 'Reports'}</strong></div>
          <div className="topbar-tools">
            <span className="topbar-date"><Icon name="calendar" size={15} />{dateFormat.format(new Date())}</span>
            <span className="topbar-divider" />
            <span className="role-pill"><span />{humanize(user.role)}</span>
            <div aria-hidden="true" className="topbar-avatar">{initials(user)}</div>
          </div>
        </header>
        <div className="page-content">
          {page === 'dashboard' ? (
            <Dashboard summary={summary} loading={dataLoading} error={error} onNavigate={navigateTo} onRefresh={refreshData} user={user} updatedAt={dashboardUpdatedAt} />
          ) : page === 'calendar' ? (
            <CalendarPage onNavigate={navigateTo} />
          ) : page === 'reports' ? (
            <Reports report={report} error={error} loading={dataLoading} onRetry={refreshData} />
          ) : (
            <ResourcePage
              busy={busy}
              error={error}
              items={items}
              loading={dataLoading}
              onAction={runAction}
              onCreate={() => setRecordDialog(true)}
              onRetry={refreshData}
              onSearch={setSearch}
              filters={activeFilters}
              onFilterChange={updateListFilter}
              listPage={listPage}
              listHasNext={listHasNext}
              onPageChange={setListPage}
              page={page}
              search={search}
              searchPending={search.trim() !== debouncedSearch}
              user={user}
            />
          )}
          <footer className="page-footer"><Brand compact /><span>FleetCare · Care for every mile.</span><span><i className="footer-online" /> All systems ready</span></footer>
        </div>
      </main>

      {recordDialog && <RecordDialog page={page} onClose={() => { setRecordDialog(false); setError('') }} onSubmit={createRecord} busy={busy} error={error} />}
      {actionDialog && <ActionDialog action={actionDialog} onClose={() => setActionDialog(null)} onSubmit={(body) => submitAction(actionDialog, body)} busy={busy} error={error} />}
    </div>
  )
}

export default App
