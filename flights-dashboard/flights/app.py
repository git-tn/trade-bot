import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
import pandas as pd
from datetime import date, timedelta

from flights import config
from flights.models import FlightLeg, FlightResult, ExploreResult
from flights import api_client


# ─── ページ設定 ────────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="フライト検索ダッシュボード",
    page_icon="✈️",
    layout="wide",
)

st.title("✈️ フライト検索ダッシュボード")

if config.DEMO_MODE:
    st.warning(
        "**デモモード稼働中** — SerpAPI キーが設定されていません。"
        " モックデータを表示しています。\n\n"
        "実際のフライトデータを取得するには `.env` ファイルに "
        "`SERPAPI_KEY=your_key` を設定してください。"
        " ([SerpAPI に登録する](https://serpapi.com/users/sign_up))"
    )


# ─── サイドバー（共通フィルター） ──────────────────────────────────────────────

with st.sidebar:
    st.header("🔧 検索フィルター")

    travel_class_label = st.selectbox(
        "座席クラス",
        options=list(config.TRAVEL_CLASSES.keys()),
        index=0,
    )

    st.subheader("乗客人数")
    adults = st.number_input("大人", min_value=1, max_value=9, value=1)
    children = st.number_input("子供 (2〜11歳)", min_value=0, max_value=8, value=0)
    infants = st.number_input("幼児 (2歳未満)", min_value=0, max_value=4, value=0)

    stops_label = st.selectbox(
        "経由回数",
        options=list(config.STOPS_OPTIONS.keys()),
        index=0,
    )

    shared_params = {
        "travel_class": config.TRAVEL_CLASSES[travel_class_label],
        "adults": int(adults),
        "children": int(children),
        "infants_in_seat": int(infants),
        "stops": config.STOPS_OPTIONS[stops_label],
    }

    st.divider()
    st.caption("Powered by SerpAPI · Google Flights")


# ─── ヘルパー関数 ──────────────────────────────────────────────────────────────

def format_duration(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return f"{h}h {m:02d}m"


def format_stops(n: int) -> str:
    if n == 0:
        return "直行"
    return f"{n}回経由"


def results_to_df(results: list[FlightResult]) -> pd.DataFrame:
    rows = []
    for r in results:
        via = ", ".join(r.layover_airports) if r.layover_airports else "—"
        rows.append({
            "航空会社": r.airline,
            "出発": f"{r.departure_airport} {r.departure_time}",
            "到着": f"{r.arrival_airport} {r.arrival_time}",
            "所要時間": format_duration(r.duration_minutes),
            "経由": format_stops(r.stops),
            "経由空港": via,
            "料金 (¥)": r.price,
        })
    df = pd.DataFrame(rows)
    return df


def show_results(results: list[FlightResult], label: str = "検索結果"):
    if not results:
        st.info("フライトが見つかりませんでした。")
        return

    st.subheader(f"📋 {label} ({len(results)} 件)")
    df = results_to_df(results)

    styled = df.style.background_gradient(
        subset=["料金 (¥)"], cmap="RdYlGn_r"
    ).format({"料金 (¥)": "¥{:,.0f}"})
    st.dataframe(styled, use_container_width=True, hide_index=True)

    cheapest = min(results, key=lambda r: r.price)
    st.success(
        f"**最安値:** {cheapest.airline} ·  "
        f"¥{cheapest.price:,} · {format_duration(cheapest.duration_minutes)} · {format_stops(cheapest.stops)}"
    )


# ─── タブ ──────────────────────────────────────────────────────────────────────

tab1, tab2, tab3 = st.tabs(["✈️ 片道・往復", "🌏 マルチシティ", "📅 最安値日程探索"])


# ──────────────────────────────────────────────────────────────────────────────
# タブ 1: 片道・往復
# ──────────────────────────────────────────────────────────────────────────────

with tab1:
    col1, col2 = st.columns([1, 3])
    with col1:
        trip_type = st.radio(
            "フライトタイプ",
            options=["片道", "往復"],
            horizontal=True,
        )

    with st.form("basic_search"):
        c1, c2 = st.columns(2)
        with c1:
            departure_id = st.text_input(
                "出発地 (空港コード or 都市名)",
                value="TYO",
                help="例: TYO, NRT, HND, OSA",
            ).strip().upper()
        with c2:
            arrival_id = st.text_input(
                "目的地 (空港コード or 都市名)",
                value="LHR",
                help="例: LHR, CDG, JFK, SYD",
            ).strip().upper()

        c3, c4 = st.columns(2)
        with c3:
            outbound_date = st.date_input(
                "出発日",
                value=date.today() + timedelta(days=30),
                min_value=date.today(),
            )
        with c4:
            if trip_type == "往復":
                return_date = st.date_input(
                    "帰国日",
                    value=date.today() + timedelta(days=37),
                    min_value=date.today() + timedelta(days=1),
                )
            else:
                st.empty()

        submitted = st.form_submit_button("🔍 検索", use_container_width=True, type="primary")

    if submitted:
        if not departure_id or not arrival_id:
            st.error("出発地と目的地を入力してください。")
        else:
            with st.spinner("フライトを検索中..."):
                if trip_type == "片道":
                    results = api_client.search_one_way(
                        departure_id, arrival_id, str(outbound_date), shared_params
                    )
                    show_results(results, f"{departure_id} → {arrival_id}")
                else:
                    results = api_client.search_round_trip(
                        departure_id, arrival_id,
                        str(outbound_date), str(return_date),
                        shared_params,
                    )
                    show_results(results, f"{departure_id} ⇆ {arrival_id}")


# ──────────────────────────────────────────────────────────────────────────────
# タブ 2: マルチシティ
# ──────────────────────────────────────────────────────────────────────────────

with tab2:
    st.markdown("**複数都市を経由する旅程を組みます。** レグを追加して出発地・目的地・日付を入力してください。")

    if "mc_legs" not in st.session_state:
        st.session_state.mc_legs = [
            {"dep": "TYO", "arr": "CDG", "date": date.today() + timedelta(days=30)},
            {"dep": "CDG", "arr": "LHR", "date": date.today() + timedelta(days=35)},
            {"dep": "LHR", "arr": "TYO", "date": date.today() + timedelta(days=40)},
        ]

    col_add, col_remove = st.columns([1, 1])
    with col_add:
        if st.button("＋ レグを追加", use_container_width=True):
            last = st.session_state.mc_legs[-1]
            st.session_state.mc_legs.append({
                "dep": last["arr"],
                "arr": "",
                "date": last["date"] + timedelta(days=5),
            })
            st.rerun()
    with col_remove:
        if len(st.session_state.mc_legs) > 2:
            if st.button("－ レグを削除", use_container_width=True):
                st.session_state.mc_legs.pop()
                st.rerun()

    st.divider()

    with st.form("multi_city_form"):
        leg_inputs = []
        for i, leg in enumerate(st.session_state.mc_legs):
            st.markdown(f"**レグ {i + 1}**")
            c1, c2, c3 = st.columns(3)
            with c1:
                dep = st.text_input(
                    "出発地",
                    value=leg["dep"],
                    key=f"mc_dep_{i}",
                ).strip().upper()
            with c2:
                arr = st.text_input(
                    "目的地",
                    value=leg["arr"],
                    key=f"mc_arr_{i}",
                ).strip().upper()
            with c3:
                d = st.date_input(
                    "日付",
                    value=leg["date"],
                    min_value=date.today(),
                    key=f"mc_date_{i}",
                )
            leg_inputs.append((dep, arr, d))

        mc_submitted = st.form_submit_button("🔍 マルチシティ検索", use_container_width=True, type="primary")

    if mc_submitted:
        legs = []
        valid = True
        for i, (dep, arr, d) in enumerate(leg_inputs):
            if not dep or not arr:
                st.error(f"レグ {i + 1}: 出発地と目的地を入力してください。")
                valid = False
                break
            legs.append(FlightLeg(departure_id=dep, arrival_id=arr, date=str(d)))
            st.session_state.mc_legs[i] = {"dep": dep, "arr": arr, "date": d}

        if valid:
            with st.spinner("マルチシティ検索中（深い検索のため少し時間がかかります）..."):
                all_leg_results = api_client.search_multi_city(legs, shared_params)

            for i, (leg, leg_results) in enumerate(zip(legs, all_leg_results)):
                with st.expander(
                    f"レグ {i + 1}: {leg.departure_id} → {leg.arrival_id}  ({leg.date})",
                    expanded=(i == 0),
                ):
                    show_results(leg_results, f"レグ {i + 1} の結果")


# ──────────────────────────────────────────────────────────────────────────────
# タブ 3: 最安値日程探索
# ──────────────────────────────────────────────────────────────────────────────

with tab3:
    st.markdown("**出発地を入力するだけで、世界中の安い行き先と最安値日程を探します。**")

    with st.form("explore_form"):
        c1, c2, c3 = st.columns(3)
        with c1:
            exp_departure = st.text_input(
                "出発地 (空港コード)",
                value="TYO",
                help="例: TYO, OSA, NGO",
            ).strip().upper()
        with c2:
            exp_month_label = st.selectbox(
                "旅行月",
                options=list(config.EXPLORE_MONTHS.keys()),
            )
        with c3:
            exp_duration_label = st.selectbox(
                "旅行期間",
                options=list(config.EXPLORE_DURATIONS.keys()),
                index=1,
            )

        exp_submitted = st.form_submit_button("🌍 最安値を探す", use_container_width=True, type="primary")

    if exp_submitted:
        if not exp_departure:
            st.error("出発地を入力してください。")
        else:
            with st.spinner("最安値の目的地を探索中..."):
                results = api_client.search_explore(
                    exp_departure,
                    config.EXPLORE_MONTHS[exp_month_label],
                    config.EXPLORE_DURATIONS[exp_duration_label],
                    shared_params,
                )

            if not results:
                st.info("結果が見つかりませんでした。")
            else:
                st.subheader(f"🗺️ 探索結果: {exp_departure} 発 ({len(results)} 件)")

                rows = []
                for r in results:
                    rows.append({
                        "目的地": r.destination,
                        "出発日": r.start_date,
                        "帰国日": r.end_date,
                        "航空会社": r.airline,
                        "経由": format_stops(r.stops),
                        "料金 (¥)": r.price,
                        "最安値": "⭐ 最安" if r.cheapest else "",
                    })

                df = pd.DataFrame(rows).sort_values("料金 (¥)")
                styled = df.style.background_gradient(
                    subset=["料金 (¥)"], cmap="RdYlGn_r"
                ).format({"料金 (¥)": "¥{:,.0f}"})
                st.dataframe(styled, use_container_width=True, hide_index=True)

                cheapest = min(results, key=lambda r: r.price)
                st.success(
                    f"**最安値の目的地:** {cheapest.destination} ·  "
                    f"¥{cheapest.price:,} · {cheapest.airline} · "
                    f"{cheapest.start_date} 〜 {cheapest.end_date}"
                )
