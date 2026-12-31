from datetime import date, timedelta
from enum import StrEnum

import streamlit as st
from dateutil.relativedelta import relativedelta
from pandas import DataFrame, Timestamp
from sqlalchemy.exc import IntegrityError

from webapp.lib import pdf
from webapp.lib.manager import DatabaseManager
from webapp.lib.models import Associate, Log, Supervisor, Workplace

MAX_ROWS = 10
MAX_DATAFRAME_HEIGHT = 350  # 10 rows, 35 pixels per row

dbm = DatabaseManager()
st.session_state.assoc_df = dbm.get_associates_as_df()
st.session_state.log_df = dbm.get_logs_as_df()
st.session_state.sp_df = dbm.get_supervisors_as_df()
st.session_state.wp_df = dbm.get_workplaces_as_df()
associates = dbm.get_associates()
supervisors = dbm.get_supervisors()
workplaces = dbm.get_workplaces()


def supervisor_label(supervisor_id: int) -> str:
    supervisor = next(s for s in supervisors if s.id == supervisor_id)
    if not supervisor:
        raise LookupError(f"Supervisor with ID {supervisor_id} not found")

    if supervisor.workplace_id:
        workplace = next(w for w in workplaces if w.id == supervisor.workplace_id)
        if workplace:
            return f"{supervisor.name} ({workplace.name})"
    return f"{supervisor.name}"


def get_week_start_sunday(dt: date) -> date:
    days_since_sunday = (dt.weekday() + 1) % 7
    return dt - timedelta(days=days_since_sunday)


def get_df_height(df: DataFrame):
    return MAX_DATAFRAME_HEIGHT if len(df) >= MAX_ROWS else "auto"


def exceeds_10_weeks(start: date, end: date) -> bool:
    start = get_week_start_sunday(start)
    end = get_week_start_sunday(end) + timedelta(days=6)
    return (end - start).days > 70


class ViewScope(StrEnum):
    Week = "Week"
    Month = "Month"


def filter_view(view_date: date, scope: ViewScope, supervisor: Supervisor | None):
    df = st.session_state.log_df

    if scope == ViewScope.Week:
        start = get_week_start_sunday(view_date)
        end = start + timedelta(days=6)
        mask = (df["date"] >= Timestamp(start)) & (df["date"] <= Timestamp(end))
    else:
        first_day_of_month = view_date.replace(day=1)
        last_day_of_month = view_date + relativedelta(days=31)
        mask = (df["date"] >= Timestamp(first_day_of_month)) & (
            df["date"] <= Timestamp(last_day_of_month)
        )

    if supervisor:
        mask = mask & (df["supervisor_id"] == supervisor.id)

    st.session_state.log_df = df.loc[mask]


def generate_pdf(
    start: date,
    end: date,
    associate: Associate | None = None,
    supervisor: Supervisor | None = None,
) -> bytes:
    df = st.session_state.log_df

    logs = []
    while start < end:
        week_end = start + timedelta(days=6)
        mask = (df["date"] >= Timestamp(start)) & (df["date"] <= Timestamp(week_end))

        a_hours_sum = df.loc[mask, "hours_a"].sum()
        a1_hours_sum = df.loc[mask, "hours_a1"].sum()
        b_hours_sum = df.loc[mask, "hours_b"].sum()
        b1_hours_sum = df.loc[mask, "hours_b1"].sum()
        b2_hours_sum = df.loc[mask, "hours_b2"].sum()

        logs.append(
            pdf.WeekLog(
                date=start,
                column_a=a_hours_sum,
                column_a1=a1_hours_sum,
                column_b=b_hours_sum,
                column_b1=b1_hours_sum,
                column_b2=b2_hours_sum,
            )
        )

        start += timedelta(days=7)

    assoc = None
    if associate is not None:
        assoc = pdf.Associate(
            first_name=associate.first_name,
            middle_name=associate.middle_name,
            last_name=associate.last_name,
            bbs_file_number=associate.bbs_file_number,
            amft_number=associate.amft_number,
        )

    sup = None
    if supervisor is not None:
        workplace = next(w for w in workplaces if w.id == supervisor.workplace_id)
        sup = pdf.Supervisor(
            name=supervisor.name,
            workplace_name=workplace.name if workplace else None,
            workplace_address=workplace.address() if workplace else None,
        )

    return pdf.Timesheet(logs, assoc=assoc, sup=sup).export_pdf()


@st.dialog("Add Associate", icon="👔", width="medium")
def add_associate_dialog():
    with st.form("Add Associate Form"):
        rows = [st.columns([1, 1, 1]), st.columns([1, 1])]
        with rows[0][0]:
            first_name = st.text_input("First Name")
        with rows[0][1]:
            middle_name = st.text_input("Middle Name")
        with rows[0][2]:
            last_name = st.text_input("Last Name")
        with rows[1][0]:
            bbs_file_number = st.number_input("BBS File Number", step=1)
        with rows[1][1]:
            amft_number = st.number_input("AMFT Number", step=1)

        if st.form_submit_button("Submit", type="primary", use_container_width=True):
            err_toast = lambda field: st.toast(
                f"{field} cannot be empty.", icon="🚫", duration=2
            )
            if not first_name:
                err_toast("First Name")
            elif not last_name:
                err_toast("Last Name")
            elif not bbs_file_number:
                err_toast("BBS File Number")
            elif not amft_number:
                err_toast("AMFT Number")
            else:
                associate = Associate(
                    first_name=first_name,
                    middle_name=middle_name,
                    last_name=last_name,
                    bbs_file_number=bbs_file_number,
                    amft_number=amft_number,
                )
                dbm.insert(associate)
                st.toast(f"Added associate {first_name} {last_name}.", icon="✅")
                st.rerun()


@st.dialog("Add Log Entry", width="medium")
def log_entry_dialog():
    with st.form("log_entry_form"):
        rows = [st.columns([1, 1]) for _ in range(4)]
        with rows[0][0]:
            date = st.date_input("🗓️ Date", required=True)
        with rows[0][1]:
            supervisor = st.selectbox(
                label="👨‍💼 Supervisor",
                options=dbm.supervisors,
                format_func=lambda s: supervisor_label(s.id),
                index=None,
                placeholder="Select a supervisor",
                required=True,
            )
        with rows[1][0]:
            hours_a = st.number_input(
                label="🫂 Direct Counseling (A)",
                value=0.0,
                min_value=0.0,
                max_value=24.0,
            )
        with rows[1][1]:
            hours_b = st.number_input(
                label="💡 Non-Clinical Experience (B)",
                value=0.0,
                min_value=0.0,
                max_value=24.0,
            )
        with rows[2][0]:
            hours_a1 = st.number_input(
                label="🩺 Diagnosis & Treatment (A1)",
                value=0.0,
                min_value=0.0,
                max_value=24.0,
            )
        with rows[2][1]:
            hours_b1 = st.number_input(
                label="🕵🏻‍♂️ Supervision, Individual, Triadic (B1)",
                value=0.0,
                min_value=0.0,
                max_value=24.0,
            )
        with rows[3][1]:
            hours_b2 = st.number_input(
                label="🔍 Supervision, Group (B2)",
                value=0.0,
                min_value=0.0,
                max_value=24.0,
            )

        submitted = st.form_submit_button(
            "Submit", type="primary", use_container_width=True
        )
        if submitted and supervisor:
            date_str = date.strftime("%Y-%m-%d")

            # Add to A and B total hours if needed
            if hours_a < hours_a1:
                hours_a += hours_a1
            if hours_b < hours_b1 + hours_b2:
                hours_b += hours_b1 + hours_b2

            log = Log(
                date=date_str,
                supervisor_id=supervisor.id,
                hours_a=hours_a,
                hours_a1=hours_a1,
                hours_b=hours_b,
                hours_b1=hours_b1,
                hours_b2=hours_b2,
            )
            try:
                dbm.insert(log)
                st.toast(f"Added log entry for {date_str}.", icon="✅")
                st.rerun()
            except IntegrityError:
                st.toast(
                    f"Log entry for {date_str} ({supervisor_label(supervisor.id)}) already exists.",
                    icon="🚫",
                    duration=2,
                )
        if submitted and not supervisor:
            # should be unreachable since supervisor is required
            st.toast("Please select a supervisor.", icon="🚫", duration=2)


@st.dialog("Add Supervisor", icon="👨‍💼")
def add_supervisor_dialog():
    def insert_supervisor(s: Supervisor):
        try:
            dbm.insert(s)
            workplace_name = f"({workplace.name})" if workplace else ""
            st.toast(f"Added new supervisor '{name}' ({workplace_name}).", icon="✅")
            st.rerun()
        except IntegrityError:
            st.toast(
                f"Supervisor name '{name}' is already taken. Please enter another name.",
                icon="🚫",
                duration=2,
            )

    with st.form("Add Supervisor Form"):
        name = st.text_input("Supervisor Name", required=True, max_chars=100)
        workplace = st.selectbox(
            "Workplace",
            options=dbm.workplaces,
            format_func=lambda w: w.name,
            index=None,
            placeholder="Select a workplace",
        )
        if st.form_submit_button("Submit", use_container_width=True, type="primary"):
            workplace_id = workplace.id if workplace else None
            insert_supervisor(Supervisor(name=name, workplace_id=workplace_id))


@st.dialog("Add Workplace", icon="🏢")
def add_workplace_dialog():
    with st.form("Add Workplace Form"):
        name = st.text_input("Workplace Name", max_chars=100, required=True)
        street = st.text_input("Street", max_chars=50)
        city = st.text_input("City", max_chars=50)

        cols = st.columns([1, 1])
        with cols[0]:
            state = st.text_input("State", max_chars=2)
        with cols[1]:
            zipcode = st.text_input("Zip Code", max_chars=5)

        submitted = st.form_submit_button(
            "Submit", use_container_width=True, type="primary"
        )
        if submitted and zipcode and not zipcode.isdigit():
            st.toast("Zip Code must be a number.", icon="🚫", duration=2)
        if submitted:
            dbm.insert(
                Workplace(
                    name=name,
                    street=street if street else None,
                    city=city if city else None,
                    state=state if state else None,
                    zipcode=zipcode if zipcode else None,
                )
            )
            st.toast(f"Added new workplace '{name}'.", icon="✅")
            st.rerun()


@st.dialog("Export PDF")
def export_pdf_dialog():
    with st.form("Export PDF Form"):
        today = date.today()  # noqa: DTZ011
        dates = st.date_input(
            "Date Range",
            value=(today, today),
            required=True,
        )

        cols = st.columns([1, 1])
        with cols[0]:
            associate = st.selectbox(
                "Associate",
                options=[a for a in associates],
                format_func=lambda a: f"{a.first_name} {a.middle_name} {a.last_name}",
                index=None,
                placeholder="Select an associate",
            )
        with cols[1]:
            supervisor = st.selectbox(
                "Supervisor",
                options=[s for s in dbm.supervisors],
                format_func=lambda s: supervisor_label(s.id),
                index=None,
                placeholder="Select a supervisor",
            )

        submitted = st.form_submit_button(
            "Prepare download", use_container_width=True, type="primary"
        )

    if submitted:
        if len(dates) != 2:
            st.toast("Missing start or end date.", icon="🚫", duration=2)
        elif exceeds_10_weeks(dates[0], dates[1]):
            st.toast("Selected date range exceeds 10 weeks.", icon="🚫", duration=2)
        else:
            start = get_week_start_sunday(dates[0])
            end = get_week_start_sunday(dates[1]) + timedelta(days=7)
            st.download_button(
                label="Download PDF",
                data=generate_pdf(start, end, associate, supervisor),
                file_name="timesheet.pdf",
                mime="application/pdf",
            )


def render_log_editor():
    row1 = st.columns([12, 58, 9, 9, 12], gap="xsmall", vertical_alignment="bottom")
    with row1[0]:
        st.subheader("Logs")
    with row1[-3]:
        view_date = st.date_input(
            "View Date",
            label_visibility="collapsed",
            key="view_scope_date",
        )
    with row1[-2]:
        view_scope = st.selectbox(
            "View Scope",
            label_visibility="collapsed",
            options=[v for v in ViewScope],
        )
    with row1[-1]:
        view_supervisor = st.selectbox(
            "View Supervisor",
            label_visibility="collapsed",
            options=[s for s in dbm.supervisors],
            format_func=lambda s: supervisor_label(s.id),
            index=None,
            placeholder="Select a supervisor",
        )
    filter_view(view_date, view_scope, view_supervisor)
    st.data_editor(
        st.session_state.log_df,
        column_config={
            "date": st.column_config.DateColumn(
                label="🗓️ Date",
                help="Log Entry Date",
                format="YYYY-MM-DD",
                disabled=True,
            ),
            "supervisor_id": st.column_config.SelectboxColumn(
                label="👨‍💼 Supervisor",
                help="Select a supervisor",
                options=(float(s.id) for s in dbm.supervisors),
                format_func=lambda id_: supervisor_label(int(id_)),
                required=True,
            ),
            "hours_a": st.column_config.NumberColumn(
                "🫂 Direct Counseling (A)",
                help="Individuals, groups, couples, and families",
                default=0.0,
                step=0.01,
            ),
            "hours_a1": st.column_config.NumberColumn(
                label="🩺 Diagnosis & Treatment (A1)",
                help="Couples, families, and children",
                default=0.0,
                step=0.01,
            ),
            "hours_b": st.column_config.NumberColumn(
                label="💡 Non-Clinical Experience (B)",
                default=0.0,
                step=0.01,
            ),
            "hours_b1": st.column_config.NumberColumn(
                label="🕵🏻‍♂️ Supervision, Individual, & Triadic (B1)",
                default=0.0,
                step=0.01,
            ),
            "hours_b2": st.column_config.NumberColumn(
                label="🔍 Supervision, Group (B2)",
                default=0.0,
                step=0.01,
            ),
        },
        column_order=[
            "date",
            "supervisor_id",
            "hours_a",
            "hours_a1",
            "hours_b",
            "hours_b1",
            "hours_b2",
        ],
        num_rows="delete",
        disabled=["_index", "id"],
        hide_index=True,
        key="log_editor",
        height=get_df_height(st.session_state.log_df),
    )
    row = st.columns([88, 12])
    with row[1]:
        st.button(
            "Add Log Entry",
            on_click=log_entry_dialog,
            use_container_width=True,
            icon="📝",
        )


def render_supervisor_editor():
    st.subheader("Supervisors")
    st.data_editor(
        st.session_state.sp_df,
        column_config={
            "name": st.column_config.TextColumn(
                label="🏷️ Name",
                required=True,
            ),
            "workplace_id": st.column_config.SelectboxColumn(
                label="🏢 Workplace",
                help="Select a workplace",
                options=(str(w.id) for w in dbm.workplaces),
                format_func=lambda id_: next(
                    w.name for w in dbm.workplaces if w.id == int(id_)
                ),
                required=False,
            ),
        },
        column_order=["name", "workplace_id"],
        num_rows="delete",
        disabled=["_index", "id"],
        hide_index=True,
        key="sp_editor",
        height=get_df_height(
            st.session_state.sp_df,
        ),
    )
    row = st.columns([88, 12])
    with row[1]:
        st.button(
            "Add Supervisor",
            on_click=add_supervisor_dialog,
            use_container_width=True,
            icon="👨‍💼",
        )


def render_workplace_editor():
    st.subheader("Workplaces")
    st.data_editor(
        st.session_state.wp_df,
        column_config={
            "name": st.column_config.TextColumn(label="🏷️ Name", required=True),
            "street": st.column_config.TextColumn(label="🛣️ Street"),
            "city": st.column_config.TextColumn(label="🏙️ City"),
            "state": st.column_config.TextColumn(label="🏛️ State"),
            "zipcode": st.column_config.NumberColumn(label="📫 Zip code"),
        },
        column_order=["name", "street", "city", "state", "zipcode"],
        num_rows="delete",
        disabled=["_index", "id"],
        hide_index=True,
        key="wp_editor",
        height=get_df_height(
            st.session_state.wp_df,
        ),
    )
    row = st.columns([88, 12])
    with row[1]:
        st.button(
            "Add Workplace",
            on_click=add_workplace_dialog,
            use_container_width=True,
            icon="🏢",
        )


def render_associate_editor():
    st.subheader("Associates")
    st.data_editor(
        st.session_state.assoc_df,
        column_config={
            "first_name": st.column_config.TextColumn("First Name", required=True),
            "middle_name": st.column_config.TextColumn("Middle Name", required=False),
            "last_name": st.column_config.TextColumn("Last Name", required=True),
            "bbs_file_number": st.column_config.NumberColumn(
                "BBS File Number", required=True
            ),
            "amft_number": st.column_config.NumberColumn("AMFT Number", required=True),
        },
        column_order=[
            "first_name",
            "middle_name",
            "last_name",
            "bbs_file_number",
            "amft_number",
        ],
        num_rows="delete",
        disabled=["_index", "id"],
        hide_index=True,
        key="assoc_editor",
        height=get_df_height(
            st.session_state.assoc_df,
        ),
    )
    row = st.columns([88, 12])
    with row[1]:
        st.button(
            "Add Associate",
            on_click=add_associate_dialog,
            use_container_width=True,
            icon="💼",
        )


st.title("📝 Timesheet")
tabs = st.tabs(["Timesheet"])
with tabs[0]:
    row = st.columns([84, 8, 8], gap="xsmall")
    with row[1]:
        if st.button("Export PDF", type="primary", use_container_width=True):
            export_pdf_dialog()
    with row[2]:
        if st.button("Save all", type="primary", use_container_width=True):
            try:
                dbm.save(Associate, st.session_state.assoc_editor)
                dbm.save(Log, st.session_state.log_editor)
                dbm.save(Supervisor, st.session_state.sp_editor)
                dbm.save(Workplace, st.session_state.wp_editor)
                st.toast("Saved all tables", icon="✅", duration=1)
                st.rerun()
            except Exception as e:  # noqa: BLE001
                st.toast(f"{e}", icon="🚫", duration="infinite")
    render_log_editor()
    st.space(size="xsmall")
    render_supervisor_editor()
    st.space(size="xsmall")
    render_workplace_editor()
    st.space(size="xsmall")
    render_associate_editor()
