import streamlit as st
import wbgapi as wb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime

# --- Page Configuration ---
st.set_page_config(
    page_title="Global Economic Monitor",
    page_icon="📈",
    layout="wide"
)

# --- Constants ---
# World Bank Indicator IDs
INDICATORS = {
    'GDP': 'NY.GDP.MKTP.CD',       # GDP (current US$)
    'INFLATION': 'FP.CPI.TOTL.ZG'  # Inflation, consumer prices (annual %)
}

# --- Data Fetching Functions (Cached for Performance) ---

@st.cache_data(ttl=86400) # Cache for 24 hours
def get_country_list():
    """Fetches a list of all countries (excluding aggregates like 'World')."""
    countries = wb.economy.DataFrame(skipAggs=True)
    # create a dictionary of code: name
    country_dict = countries['name'].to_dict()
    # Sort by name
    sorted_countries = dict(sorted(country_dict.items(), key=lambda item: item[1]))
    return sorted_countries

@st.cache_data(ttl=3600) # Cache for 1 hour
def get_economic_data(country_code):
    """Fetches GDP and Inflation data for a specific country."""
    
    # Fetch data for the last 30 years
    data = wb.data.DataFrame(
        list(INDICATORS.values()), 
        country_code, 
        time=range(1995, datetime.now().year), 
        labels=True
    )
    
    # Transpose to make years the index
    # The dataframe usually comes with indicators as index and years as columns, or vice versa depending on formatting
    # WBGAPI default: Index=Economy, Columns='YR2020', 'YR2021'... OR Index=['economy', 'series']
    
    # Let's request it in a specific format to be safe
    # Using 'series' as columns makes it easier
    data = wb.data.DataFrame(
        list(INDICATORS.values()), 
        country_code, 
        time=range(1995, datetime.now().year),
        columns='series'
    )
    
    # Rename columns for clarity (Mapping IDs to readable names)
    data = data.rename(columns={
        INDICATORS['GDP']: 'GDP',
        INDICATORS['INFLATION']: 'Inflation'
    })
    
    # The index is likely 'YR2020' etc. Clean it to be just integers
    data.index = data.index.map(lambda x: int(x.replace('YR', '')))
    
    # Sort by year ascending
    data = data.sort_index()
    
    return data

# --- Main App Interface ---

st.title("🌍 Global Economic Monitor")
st.markdown("### GDP & Inflation Rate Analysis Dashboard")

# 1. Sidebar for Selection
st.sidebar.header("Settings")

try:
    countries = get_country_list()
    
    # Create options list (Name) and lookup dict (Name -> Code)
    country_names = list(countries.values())
    name_to_code = {v: k for k, v in countries.items()}
    
    # Default selection: United States
    default_index = country_names.index('United States') if 'United States' in country_names else 0
    
    selected_country_name = st.sidebar.selectbox(
        "Select a Country",
        country_names,
        index=default_index
    )
    
    selected_code = name_to_code[selected_country_name]
    
    st.sidebar.markdown("---")
    st.sidebar.info(f"**Data Source:** World Bank Open Data API.\n\nShowing data for: **{selected_country_name}** ({selected_code})")

    # 2. Fetch Data
    with st.spinner(f"Fetching data for {selected_country_name}..."):
        df = get_economic_data(selected_code)

    if df.empty:
        st.error(f"No data found for {selected_country_name}. Please try another country.")
    else:
        # 3. Calculate Metrics (Latest available vs Previous Year)
        # Drop rows where both GDP and Inflation are NaN to find true latest data
        valid_df = df.dropna(how='all')
        
        if not valid_df.empty:
            latest_year = valid_df.index.max()
            latest_data = valid_df.loc[latest_year]
            
            # Helper to get previous value (handling missing years)
            prev_year = latest_year - 1
            prev_data = valid_df.loc[prev_year] if prev_year in valid_df.index else None
            
            # --- Dashboard Metrics Row ---
            col1, col2, col3 = st.columns(3)
            
            with col1:
                # GDP Metric
                current_gdp = latest_data.get('GDP')
                prev_gdp = prev_data.get('GDP') if prev_data is not None else None
                
                if pd.notna(current_gdp):
                    val_str = f"${current_gdp:,.0f}"
                    delta_str = f"{((current_gdp - prev_gdp)/prev_gdp)*100:.1f}%" if (prev_gdp and pd.notna(prev_gdp)) else None
                    st.metric(label=f"GDP ({latest_year})", value=val_str, delta=delta_str)
                else:
                    st.metric(label="GDP", value="N/A")

            with col2:
                # Inflation Metric
                current_inf = latest_data.get('Inflation')
                prev_inf = prev_data.get('Inflation') if prev_data is not None else None
                
                if pd.notna(current_inf):
                    val_str = f"{current_inf:.2f}%"
                    delta_str = f"{current_inf - prev_inf:.2f}%" if (prev_inf and pd.notna(prev_inf)) else None
                    st.metric(label=f"Inflation Rate ({latest_year})", value=val_str, delta=delta_str, delta_color="inverse")
                else:
                    st.metric(label="Inflation Rate", value="N/A")

            with col3:
                st.write("#### 💡 Quick Insight")
                if pd.notna(current_inf) and current_inf > 5:
                    st.warning("⚠️ High Inflation Detected")
                elif pd.notna(current_inf) and current_inf < 0:
                    st.info("📉 Deflationary Period")
                else:
                    st.success("✅ Moderate Inflation Levels")

            st.markdown("---")

            # 4. Interactive Charts
            tab1, tab2, tab3 = st.tabs(["📊 GDP Analysis", "📈 Inflation Trends", "📝 Comparison Table"])

            with tab1:
                st.subheader(f"Gross Domestic Product (GDP) - {selected_country_name}")
                
                # Calculate YoY Growth manually for graph
                df['GDP_Growth'] = df['GDP'].pct_change() * 100
                
                # Dual axis chart for GDP and GDP Growth
                fig_gdp = go.Figure()
                
                # Bar for absolute GDP
                fig_gdp.add_trace(go.Bar(
                    x=df.index, 
                    y=df['GDP'], 
                    name='GDP (USD)',
                    marker_color='rgb(55, 83, 109)'
                ))
                
                # Line for Growth Rate
                fig_gdp.add_trace(go.Scatter(
                    x=df.index, 
                    y=df['GDP_Growth'], 
                    name='GDP Growth (%)',
                    yaxis='y2',
                    line=dict(color='rgb(26, 118, 255)', width=3)
                ))

                fig_gdp.update_layout(
                    title=f"GDP History (USD)",
                    xaxis_title="Year",
                    yaxis_title="GDP (Current US$)",
                    yaxis2=dict(
                        title="Growth Rate (%)",
                        overlaying='y',
                        side='right',
                        showgrid=False
                    ),
                    legend=dict(x=0.01, y=0.99),
                    hovermode="x unified"
                )
                st.plotly_chart(fig_gdp, use_container_width=True)
                st.caption("Bar: Total GDP in USD. Line: Year-over-Year Growth percentage.")

            with tab2:
                st.subheader(f"Inflation Rate (CPI) - {selected_country_name}")
                
                fig_inf = px.line(
                    df, 
                    x=df.index, 
                    y="Inflation", 
                    markers=True,
                    title="Annual Consumer Price Inflation (%)",
                    labels={'index': 'Year', 'Inflation': 'Inflation (%)'}
                )
                fig_inf.update_traces(line_color='#FF4B4B', line_width=3)
                fig_inf.add_hline(y=0, line_dash="dash", line_color="gray")
                st.plotly_chart(fig_inf, use_container_width=True)

            with tab3:
                st.subheader("Historical Data Table")
                # Format the table for better display
                display_df = df[['GDP', 'Inflation']].sort_index(ascending=False)
                display_df['GDP'] = display_df['GDP'].apply(lambda x: f"${x:,.2f}" if pd.notna(x) else "N/A")
                display_df['Inflation'] = display_df['Inflation'].apply(lambda x: f"{x:.2f}%" if pd.notna(x) else "N/A")
                st.dataframe(display_df, use_container_width=True)

    # 5. Educational Content: Factors Affecting Indicators
    st.markdown("---")
    st.header("📚 Economic Factors Explained")
    
    col_f1, col_f2 = st.columns(2)
    
    with col_f1:
        st.subheader("Factors Affecting GDP")
        st.write("""
        GDP (Gross Domestic Product) represents the total monetary value of all finished goods and services made within a country.
        
        * **Consumption (C):** Total spending by households on goods and services. High confidence leads to high consumption.
        * **Investment (I):** Capital expenditures by businesses (machinery, factories). Affected by interest rates and business optimism.
        * **Government Spending (G):** Expenditures on infrastructure, defense, and public services.
        * **Net Exports (NX):** The value of a country's exports minus its imports.
        """)
        
    with col_f2:
        st.subheader("Factors Affecting Inflation")
        st.write("""
        Inflation is the rate at which the general level of prices for goods and services is rising.
        
        * **Demand-Pull:** When demand for goods/services exceeds production capacity. "Too much money chasing too few goods."
        * **Cost-Push:** When production costs increase (e.g., rising oil prices, wages), companies raise prices to maintain margins.
        * **Monetary Policy:** Central banks (like the Fed) manage money supply. Printing too much money often devalues currency.
        * **Exchange Rates:** A weaker currency makes imported goods more expensive, driving up local inflation.
        """)

except Exception as e:
    st.error(f"An error occurred while connecting to the World Bank API: {e}")
    st.warning("Please check your internet connection or try again later.")
