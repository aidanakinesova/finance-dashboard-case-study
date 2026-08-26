import pandas as pd
import altair as alt
import streamlit as st

st.set_page_config(page_title="Product X Finance Dashboard v2", layout="wide")

# ---------------------------------------------------------------------------
# DATA
# ---------------------------------------------------------------------------

CORE_START = "2025-10-01"


@st.cache_data
def load_data() -> pd.DataFrame:
    df = pd.read_csv("dashboard_data.csv")
    df["month"] = pd.to_datetime(df["month"])
    return df


df = load_data()
core = df[df["month"] >= CORE_START].copy()


def agg(g: pd.DataFrame) -> pd.DataFrame:
    out = g.agg(orders=("orders_count", "sum"), payout=("total_payout_usd", "sum"))
    out["aov"] = out["payout"] / out["orders"]
    return out


# ---------------------------------------------------------------------------
# HEADER + DATA QUALITY NOTE
# ---------------------------------------------------------------------------

st.title("Product X — Finance Dashboard")
st.info(
    "**Dashboard period:** Oct–Dec 2025. "
    "**Data quality note:** Mar–Sep 2025 contains an anomalous payout pattern and is excluded from core KPI analysis. "
)

# ---------------------------------------------------------------------------
# TOP FILTERS (apply to every page below)
# ---------------------------------------------------------------------------

with st.expander("Filters", expanded=True):
    fc1, fc2, fc3, fc4, fc5, fc6 = st.columns(6)

    months = sorted(core["month"].unique())
    month_labels = [m.strftime("%Y-%m") for m in months]
    selected_months = fc1.multiselect("Date", month_labels, default=month_labels)

    countries = sorted(core["vat_geo"].unique())
    selected_countries = fc2.multiselect("Country", countries, default=[])

    providers = sorted(core["provider"].unique())
    selected_providers = fc3.multiselect("Provider", providers, default=[])

    payment_types = sorted(core["order_payment_type"].unique())
    selected_payment_types = fc4.multiselect("Payment Type", payment_types, default=[])

    payment_methods = sorted(core["payment_method"].unique())
    selected_payment_methods = fc5.multiselect(
        "Payment Method", payment_methods, default=[]
    )

    offers = sorted(core["offer"].dropna().unique())
    selected_offers = fc6.multiselect("Offer", offers, default=[])

filtered = core.copy()
filtered = filtered[filtered["month"].dt.strftime("%Y-%m").isin(selected_months)]
if selected_countries:
    filtered = filtered[filtered["vat_geo"].isin(selected_countries)]
if selected_providers:
    filtered = filtered[filtered["provider"].isin(selected_providers)]
if selected_payment_types:
    filtered = filtered[filtered["order_payment_type"].isin(selected_payment_types)]
if selected_payment_methods:
    filtered = filtered[filtered["payment_method"].isin(selected_payment_methods)]
if selected_offers:
    filtered = filtered[filtered["offer"].isin(selected_offers)]

# ---------------------------------------------------------------------------
# PAGE NAVIGATION
# ---------------------------------------------------------------------------

page = st.sidebar.radio(
    "Page",
    [
        "1. Executive Overview",
        "2. Monetization",
        "3. Payment Performance",
        "4. Geography",
        "5. Insights",
    ],
)

# ===========================================================================
# PAGE 1 — EXECUTIVE OVERVIEW
# ===========================================================================
if page == "1. Executive Overview":
    total_orders = int(filtered["orders_count"].sum())
    total_payout = filtered["total_payout_usd"].sum()
    aov = total_payout / total_orders if total_orders else 0
    recurring_payout = filtered.loc[
        filtered["order_payment_type"] == "recurring", "total_payout_usd"
    ].sum()
    recurring_share = recurring_payout / total_payout * 100 if total_payout else 0
    top_provider = (
        filtered.groupby("provider")["total_payout_usd"].sum().idxmax()
        if not filtered.empty
        else "-"
    )
    top_market = (
        filtered.groupby("vat_geo")["total_payout_usd"].sum().idxmax()
        if not filtered.empty
        else "-"
    )

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Total Payout", f"${total_payout:,.0f}")
    k2.metric("Orders", f"{total_orders:,}")
    k3.metric("Payout / Order", f"${aov:,.2f}")
    k4.metric("Recurring Share", f"{recurring_share:,.1f}%")
    k5.metric("Top Market", top_market)
    k6.metric("Top Provider", top_provider)

    st.divider()

    st.subheader("Monthly Payout & Orders")
    monthly = agg(filtered.groupby("month")).reset_index()
    base = alt.Chart(monthly).encode(x="month:T")
    payout_line = base.mark_line(point=True, color="#4C78A8").encode(
        y=alt.Y("payout:Q", axis=alt.Axis(title="Payout, $")),
        tooltip=["month:T", "payout:Q", "orders:Q"],
    )
    st.altair_chart(payout_line, use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Payout by Payment Type")
        by_type = agg(filtered.groupby("order_payment_type")).reset_index()
        chart = (
            alt.Chart(by_type)
            .mark_bar()
            .encode(
                x="order_payment_type:N",
                y="payout:Q",
                tooltip=["order_payment_type", "orders", "payout", "aov"],
            )
        )
        st.altair_chart(chart, use_container_width=True)

    with c2:
        st.subheader("Payout by Country (top 15)")
        by_country = agg(filtered.groupby("vat_geo")).reset_index()
        by_country = by_country.sort_values("payout", ascending=False).head(15)
        chart = (
            alt.Chart(by_country)
            .mark_bar()
            .encode(
                x=alt.X("vat_geo:N", sort="-y"),
                y="payout:Q",
                tooltip=["vat_geo", "orders", "payout", "aov"],
            )
        )
        st.altair_chart(chart, use_container_width=True)

# ======================================================================
# PAGE 2 — MONETIZATION
# =======================================================================
elif page == "2. Monetization":
    st.subheader("First vs Recurring vs Upsell")
    by_type = agg(filtered.groupby("order_payment_type")).reset_index()
    by_type["order_share"] = by_type["orders"] / by_type["orders"].sum() * 100
    by_type["payout_share"] = by_type["payout"] / by_type["payout"].sum() * 100
    st.dataframe(by_type, use_container_width=True, hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        chart = (
            alt.Chart(by_type)
            .mark_bar()
            .encode(x="order_payment_type:N", y="order_share:Q")
            .properties(title="Order share, %")
        )
        st.altair_chart(chart, use_container_width=True)
    with c2:
        chart = (
            alt.Chart(by_type)
            .mark_bar()
            .encode(x="order_payment_type:N", y="payout_share:Q")
            .properties(title="Payout share, %")
        )
        st.altair_chart(chart, use_container_width=True)

    st.divider()

    st.subheader("Offer Performance (known offers only)")
    by_offer = agg(
        filtered[filtered["offer"].notna()].groupby("offer")
    ).reset_index()
    by_offer["offer"] = by_offer["offer"].astype(str)
    by_offer["payout_share"] = by_offer["payout"] / by_offer["payout"].sum() * 100
    st.dataframe(by_offer, use_container_width=True, hide_index=True)
    st.caption(
        "99%+ of upsell orders have no offer value — offer comparisons here "
        "mostly reflect first/recurring orders."
    )

    st.divider()

    st.subheader("Offer × Payment Type (AOV)")
    pivot_src = filtered[filtered["offer"].notna()].copy()
    pivot_src["offer"] = pivot_src["offer"].astype(str)
    heat = agg(
        pivot_src.groupby(["offer", "order_payment_type"])
    ).reset_index()
    chart = (
        alt.Chart(heat)
        .mark_rect()
        .encode(
            x="order_payment_type:N",
            y="offer:N",
            color=alt.Color("aov:Q", scale=alt.Scale(scheme="blues")),
            tooltip=["offer", "order_payment_type", "orders", "payout", "aov"],
        )
    )
    st.altair_chart(chart, use_container_width=True)

    st.divider()

    st.subheader("AOV Trend")
    monthly = agg(filtered.groupby("month")).reset_index()
    chart = (
        alt.Chart(monthly)
        .mark_line(point=True, color="#E45756")
        .encode(x="month:T", y="aov:Q", tooltip=["month:T", "aov:Q"])
    )
    st.altair_chart(chart, use_container_width=True)

# ===============================================
# PAGE 3 — PAYMENT PERFORMANCE
# ===========================================================================
elif page == "3. Payment Performance":
    st.subheader("Provider Ranking")
    by_provider = agg(filtered.groupby("provider")).reset_index()
    by_provider["payout_share"] = (
        by_provider["payout"] / by_provider["payout"].sum() * 100
    )
    by_provider = by_provider.sort_values("payout", ascending=False)
    st.dataframe(by_provider, use_container_width=True, hide_index=True)
    st.caption(
        "Provider mix is heavily "
        "geography-dependent (Razorpay is ~98% India). Use the tables "
        "below to compare providers within the same country / payment type "
        "before making routing decisions."
    )

    st.divider()

    st.subheader("Provider × Country (top 10 countries by payout)")
    top_countries = (
        filtered.groupby("vat_geo")["total_payout_usd"].sum()
        .sort_values(ascending=False)
        .head(10)
        .index
    )
    sub = filtered[filtered["vat_geo"].isin(top_countries)]
    heat = agg(sub.groupby(["provider", "vat_geo"])).reset_index()
    chart = (
        alt.Chart(heat)
        .mark_rect()
        .encode(
            x=alt.X("vat_geo:N", sort=list(top_countries)),
            y="provider:N",
            color=alt.Color("aov:Q", scale=alt.Scale(scheme="greens")),
            tooltip=["provider", "vat_geo", "orders", "payout", "aov"],
        )
    )
    st.altair_chart(chart, use_container_width=True)

    st.divider()

    st.subheader("Provider × Payment Type (AOV)")
    heat2 = agg(
        filtered.groupby(["provider", "order_payment_type"])
    ).reset_index()
    chart = (
        alt.Chart(heat2)
        .mark_rect()
        .encode(
            x="order_payment_type:N",
            y="provider:N",
            color=alt.Color("aov:Q", scale=alt.Scale(scheme="oranges")),
            tooltip=["provider", "order_payment_type", "orders", "payout", "aov"],
        )
    )
    st.altair_chart(chart, use_container_width=True)

    st.divider()

    st.subheader("Payment Method AOV")
    by_method = agg(filtered.groupby("payment_method")).reset_index()
    chart = (
        alt.Chart(by_method)
        .mark_bar()
        .encode(
            x="payment_method:N",
            y="aov:Q",
            tooltip=["payment_method", "orders", "payout", "aov"],
        )
    )
    st.altair_chart(chart, use_container_width=True)
    st.caption(
        "Heads-up: provider = Paypal and payment_method = paypal overlap "
        "~99% — they're essentially the same transactions, not two "
        "independent signals."
    )

# ===========================================================================
# PAGE 4 — GEOGRAPHY
# ===========================================================================
elif page == "4. Geography":
    st.subheader("Country Ranking")
    by_country = agg(filtered.groupby("vat_geo")).reset_index()
    by_country = by_country.sort_values("payout", ascending=False)
    st.dataframe(by_country.head(25), use_container_width=True, hide_index=True)

    chart = (
        alt.Chart(by_country.head(15))
        .mark_bar()
        .encode(
            x=alt.X("vat_geo:N", sort="-y"),
            y="payout:Q",
            tooltip=["vat_geo", "orders", "payout", "aov"],
        )
    )
    st.altair_chart(chart, use_container_width=True)

    st.divider()

    st.subheader("Country Drill-down")
    default_country = by_country["vat_geo"].iloc[0] if not by_country.empty else None
    drill_country = st.selectbox(
        "Select country", by_country["vat_geo"].tolist(), index=0
    )
    drill = filtered[filtered["vat_geo"] == drill_country]

    dc1, dc2, dc3 = st.columns(3)
    with dc1:
        st.markdown("**Provider mix**")
        t = agg(drill.groupby("provider")).reset_index().sort_values(
            "payout", ascending=False
        )
        st.dataframe(t, use_container_width=True, hide_index=True)
    with dc2:
        st.markdown("**Payment method**")
        t = agg(drill.groupby("payment_method")).reset_index().sort_values(
            "payout", ascending=False
        )
        st.dataframe(t, use_container_width=True, hide_index=True)
    with dc3:
        st.markdown("**Payment type**")
        t = agg(drill.groupby("order_payment_type")).reset_index().sort_values(
            "payout", ascending=False
        )
        st.dataframe(t, use_container_width=True, hide_index=True)

# ===========================================================================
# PAGE 5 — INSIGHTS
# ===========================================================================
elif page == "5. Insights":
    st.header("5 Key Insights")

    insights = [
        (
            "Recurring is the core monetization engine",
            "Recurring orders make up 63.3% of all orders, but bring in "
            "70.3% of the payout -- the average recurring order is worth "
            "$46.79, compared to $25.35 for a first-time purchase.",
            "Focus on keeping subscribers renewing and recovering failed "
            "payments -- that's where most of the money actually comes from.",
        ),
        (
            "Offer 8484 brings in more value than its size suggests",
            "Offer 8484 makes up 16.6% of orders with a known offer, but "
            "brings in 26.8% of the payout. Its recurring AOV is $82.79, "
            "almost double offer 2828's $41.15. This isn't because it "
            "converts better - it's simply a higher price tier: 2828 goes "
            "$19.99 -> $39.99 -> $99.99 across first/recurring/upsell, while "
            "8484 goes $39.99 -> $79.99 -> $119.99, roughly double at every "
            "step.",
            "Worth testing if more eligible recurring users could be shown "
            "offer 8484 the opportunity is in exposure, not in changing "
            "behavior.",
        ),
        (
            "December's growth came from value, not more orders",
            "Recurring orders actually dropped 2.0% from November to "
            "December, but payout still grew 1.6%, because the average "
            "order value rose 3.6% (from $46.57 to $48.26). It wasn't a "
            "different mix of offers, countries or payment methods (that "
            "stayed basically the same), and it wasn't a price change "
            "either (the typical price per offer was identical both "
            "months). It looks like there were simply fewer discounted or "
            "unusual low-value orders in December -- more people paid full "
            "price.",
            "Track order count and AOV together, not just order count -- "
            "looking at orders alone would have made December look like a "
            "slowdown when it wasn't. Worth keeping an eye on how much of "
            "the payout comes from full-price vs discounted orders over "
            "time.",
        ),
        (
            "Which payment provider is \"best\" depends on the country",
            "PayPal comes out on top globally (as both a provider and a "
            "payment method — they're almost the same set of transactions, "
            "about 99% overlap). Razorpay looks weak overall (AOV $38.39), "
            "but inside India specifically it's actually the strongest "
            "provider (AOV $43.11 vs $40.67 for Nuvei there).",
            "Don't rely on a single global ranking for providers — compare "
            "them country by country and payment type by payment type "
            "instead.",
        ),
        (
            "USA drives volume, Western Europe (esp UK) drives value",
            "USA accounts for 27.7% of orders but has an AOV of $40.81. "
            "The UK is only 5.2% of orders, but its AOV is $57.94 — 42% "
            "higher. This isn't because UK customers buy a different mix "
            "of offers or payment types (the mix is nearly the same as "
            "USA) - it's a real, deliberate price difference: the same "
            "offer is priced about 55% higher in the UK. Most other "
            "countries are priced the same as the US, so this higher "
            "pricing is currently only applied to a small group of "
            "markets.",
            "Worth testing whether this kind of premium pricing could "
            "work in other markets too, not just the UK. As a rough "
            "illustration: USA payout was $7.35M"
            "this quarter - even a cautious 5-10% price test (assuming order volume stays the "
            "same) would be worth roughly $370K - $735K. This isn't a "
            "forecast, just a sense of scale - the real number depends on "
            "how much a price change affects order volume, which this "
            "data can't tell us.",
        ),
    ]

    for i, (finding, evidence, recommendation) in enumerate(insights, 1):
        st.markdown(f"### {i}. {finding}")
        st.markdown(f"**Evidence:** {evidence}")
        st.markdown(f"**Recommendation:** {recommendation}")
        st.markdown("")

        st.caption(
        "Note: Apple Pay tends to have a higher AOV than card across most "
        "providers, even when comparing within the same provider — a "
        "smaller signal, but real, and worth testing further."
    )

    st.divider()

    st.subheader("Bottom line")
    st.markdown(
        "The business brought in **$27.4M in payout from 651.6K orders** "
        "between October and December 2025. Most of that comes from "
        "recurring subscriptions, and Offer 8484 along with high-value "
        "European markets — especially the UK, where the same offer is "
        "priced about 55% higher than in the US — bring in more per "
        "order. "
        "There's also a gap in the data: almost all upsell orders are "
        "missing their offer value, and payout reporting looked "
        "structurally different before October, which is why that period "
        "was left out of the core analysis."
    )
