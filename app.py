import requests
import streamlit as st
import pandas as pd

API_BASE = "https://api.pr.social/api/v1"
TIMEOUT = 15

st.set_page_config(
    page_title="PR Social Worker",
    page_icon="🤖",
    layout="wide",
)

st.title("🤖 PR Social Worker")
st.caption("Read-only dashboard for checking your PR.SOCIAL API account.")

st.info(
    "This app only reads account and service information. "
    "It does not take orders, like, follow, post, or report task completions."
)

with st.sidebar:
    st.header("🔐 API connection")
    api_key = st.text_input(
        "PR.SOCIAL API key",
        type="password",
        placeholder="Enter your prsa_ key",
        help="Your key is used only for requests during this app session. "
             "Do not share it or paste it into chat.",
    )
    st.caption("The key is not written into this app's source files.")

    connect_clicked = st.button(
        "Test connection",
        type="primary",
        use_container_width=True,
    )

def api_get(endpoint: str, key: str, extra_params=None):
    """Make a read-only HTTPS GET request to the documented API."""
    params = {"api_token": key}
    if extra_params:
        params.update(extra_params)

    response = requests.get(
        f"{API_BASE}{endpoint}",
        params=params,
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    data = response.json()

    # PR.SOCIAL may return API errors in JSON even with HTTP 200.
    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError(str(data["error"]))
    return data

if connect_clicked:
    if not api_key:
        st.sidebar.error("Enter your API key first.")
    elif not api_key.startswith("prsa_"):
        st.sidebar.error("The key should start with prsa_. Check it and try again.")
    else:
        try:
            with st.spinner("Checking your API connection..."):
                services_data = api_get("/services", api_key)
            st.session_state["api_key_session"] = api_key
            st.session_state["connection_ok"] = True
            st.session_state["services_data"] = services_data
            st.sidebar.success("Connection successful.")
        except requests.exceptions.Timeout:
            st.sidebar.error("The API took too long to respond. Try again later.")
        except requests.exceptions.RequestException:
            st.sidebar.error("Could not reach the API. Check your internet connection.")
        except Exception as exc:
            st.sidebar.error(f"API returned an error: {exc}")

key = st.session_state.get("api_key_session")

if not key:
    st.subheader("Welcome")
    st.write("Enter your API key in the sidebar, then select **Test connection**.")
    st.markdown(
        """
        **What this dashboard can show**
        - API connection status
        - Available services
        - Linked account status and account-check verdicts
        - Instagram confirmation states
        - Task totals reported by linked accounts, when available
        """
    )
    st.warning(
        "PR.SOCIAL says API keys are issued by its team; they are not created "
        "inside this dashboard. Never give your key to another person."
    )
    st.stop()

st.success("API connection is active.")

tab_overview, tab_accounts, tab_services, tab_confirmation = st.tabs(
    ["Overview", "Accounts", "Services", "Instagram confirmation"]
)

def load_data(endpoint, params=None):
    try:
        return api_get(endpoint, key, params)
    except requests.exceptions.Timeout:
        st.error("The API request timed out. Please try again.")
    except requests.exceptions.RequestException:
        st.error("Network error while contacting PR.SOCIAL.")
    except Exception as exc:
        st.error(f"API error: {exc}")
    return None

with tab_overview:
    st.subheader("Account overview")
    refresh = st.button("Refresh dashboard", key="refresh_overview")
    if refresh or "overview_loaded" not in st.session_state:
        accounts_data = load_data("/accounts", {"page": 1, "limit": 500})
        services_data = load_data("/services")
        if accounts_data is not None:
            st.session_state["accounts_data"] = accounts_data
        if services_data is not None:
            st.session_state["services_data"] = services_data
        st.session_state["overview_loaded"] = True

    accounts_data = st.session_state.get("accounts_data", {})
    services_data = st.session_state.get("services_data", {})

    accounts = accounts_data.get("accounts", []) if isinstance(accounts_data, dict) else []
    services = services_data.get("services", []) if isinstance(services_data, dict) else []

    active_accounts = [
        a for a in accounts
        if isinstance(a, dict) and a.get("status", "active") == "active"
    ]
    completed = sum(
        int(a.get("tasks_completed") or 0)
        for a in active_accounts
        if str(a.get("tasks_completed") or "0").isdigit()
    )
    passed = sum(1 for a in active_accounts if a.get("check_status") == "passed")
    pending = sum(1 for a in active_accounts if a.get("check_status") == "pending")
    failed = sum(1 for a in active_accounts if a.get("check_status") == "failed")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Active accounts", len(active_accounts))
    c2.metric("Available services", len(services))
    c3.metric("Tasks completed", completed)
    c4.metric("Checks passed", passed)

    st.caption(
        f"Account checks: {pending} pending · {failed} failed. "
        "Task total is the sum of tasks_completed returned for linked accounts."
    )

with tab_accounts:
    st.subheader("Linked accounts")
    if st.button("Load accounts", key="load_accounts"):
        data = load_data("/accounts", {"page": 1, "limit": 500})
        if data is not None:
            st.session_state["accounts_data"] = data

    data = st.session_state.get("accounts_data")
    if data is None:
        st.write("Select **Load accounts** or refresh the dashboard.")
    else:
        rows = data.get("accounts", []) if isinstance(data, dict) else []
        if rows:
            df = pd.DataFrame(rows)
            wanted = [
                "platform", "username", "status", "check_status",
                "check_reason", "followers", "posts", "tasks_completed",
            ]
            shown = [col for col in wanted if col in df.columns]
            st.dataframe(df[shown], use_container_width=True, hide_index=True)
        else:
            st.write("No linked accounts were returned.")

with tab_services:
    st.subheader("Available services")
    if st.button("Load services", key="load_services"):
        data = load_data("/services")
        if data is not None:
            st.session_state["services_data"] = data

    data = st.session_state.get("services_data")
    if data is None:
        st.write("Select **Load services** or refresh the dashboard.")
    else:
        rows = data.get("services", []) if isinstance(data, dict) else []
        if rows:
            df = pd.DataFrame(rows)
            wanted = ["service_id", "name", "platform", "action", "reward", "available", "delay"]
            shown = [col for col in wanted if col in df.columns]
            st.dataframe(df[shown], use_container_width=True, hide_index=True)
        else:
            st.write("No services were returned.")

with tab_confirmation:
    st.subheader("Instagram confirmation")
    st.write(
        "This checks the current confirmation state only. "
        "It does not request a confirmation post or perform any Instagram action."
    )
    if st.button("Check confirmation status", key="check_confirmation"):
        data = load_data("/accounts/confirm")
        if data is not None:
            st.session_state["confirmation_data"] = data

    data = st.session_state.get("confirmation_data")
    if data is not None:
        rows = data.get("accounts", []) if isinstance(data, dict) else []
        if rows:
            df = pd.DataFrame(rows)
            wanted = ["username", "state", "retry_after", "confirmed_at"]
            shown = [col for col in wanted if col in df.columns]
            st.dataframe(df[shown], use_container_width=True, hide_index=True)
        else:
            st.write("No Instagram accounts currently need confirmation.")

st.divider()
st.caption(
    "Privacy: this app does not save the API key to a file or database. "
    "For best security, use a private deployment and disconnect when finished."
)
