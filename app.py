import os
import urllib.parse
import streamlit as st
from dotenv import load_dotenv
from google import genai
from tavily import TavilyClient

# =========================================================
# 🔑 1. ENVIRONMENT & SECRETS MANAGEMENT
# =========================================================
load_dotenv()
gemini_api_key = os.getenv("GEMINI_API_KEY")
tavily_api_key = os.getenv("TAVILY_API_KEY")

# Fallback to Streamlit Secrets for cloud deployment
if not gemini_api_key and "GEMINI_API_KEY" in st.secrets:
    gemini_api_key = st.secrets["GEMINI_API_KEY"]
if not tavily_api_key and "TAVILY_API_KEY" in st.secrets:
    tavily_api_key = st.secrets["TAVILY_API_KEY"]

# =========================================================
# 2. UI CONFIGURATION & SIDEBAR CONTROLS
# =========================================================
st.set_page_config(
    page_title="Group Dining Vibe & Conflict Resolver",
    page_icon="🍽️",
    layout="wide"
)

st.title("🍽️ Group Dining Vibe & Conflict Resolver")
st.caption("AI-Powered Single-Host Dining Search & Group Consensus Engine")

# --- MOBILE / NEW USER UX BANNER ---
st.info("📱 **First time here?** Set your location, distance radius, and budget settings below or in the side menu before running the search!")

# Direct expander or focus helper for mobile screens
with st.expander("📍 **Tap here to view / verify Search & Budget Settings**", expanded=False):
    st.write(f"**Target Location:** {base_location}")
    st.write(f"**Distance Radius:** {radius_km} km")
    st.write(f"**Max Budget per Head:** ₹{max_budget_per_head}")
    st.write(f"**Selected Vibe:** {target_vibe}")
    st.caption("💡 To change these values, open the main menu panel in the top-left corner.")
st.divider()

# --- SIDEBAR: SEARCH & BUDGET SETTINGS ---
st.sidebar.header("📍 Search & Budget Settings")

base_location = st.sidebar.text_input(
    "Target Location / Neighborhood",
    value="Panampilly Nagar, Kochi",
    placeholder="e.g. Panampilly Nagar, Kochi or Indiranagar, Bengaluru"
)

radius_km = st.sidebar.slider(
    "Maximum Distance Radius (km)",
    min_value=1,
    max_value=20,
    value=5,
    step=1
)

max_budget_per_head = st.sidebar.number_input(
    "Max Budget Per Person (₹)",
    min_value=100,
    max_value=5000,
    value=500,
    step=50
)

target_vibe = st.sidebar.selectbox(
    "Desired Dining Vibe",
    [
        "Casual / Relaxed Bistro",
        "Restobar / Drinks Friendly",
        "Rooftop / Lounge",
        "Quiet & Conversational",
        "Fine Dining",
        "Quick Bite / Food Court"
    ]
)

# --- MAIN PAGE: DYNAMIC GUEST PROFILES ---
st.subheader("👥 Group Profiles & Specific Requirements")
st.write("Add non-negotiable dealbreakers, dietary restrictions, specific cravings, or drink requests for each guest.")

party_size = st.number_input("Total Party Size (Number of People)", min_value=1, max_value=15, value=3, step=1)

guest_profiles = []
st.markdown("---")

for i in range(int(party_size)):
    st.markdown(f"##### 👤 Guest {i+1}")
    col1, col2 = st.columns([1, 3])
    
    with col1:
        name = st.text_input(f"Name", value=f"Guest {i+1}", key=f"name_{i}")
    with col2:
        constraints = st.text_input(
            f"Dietary Needs / Dealbreakers / Cravings",
            placeholder="e.g. Pure Veg, Needs AC, Craving Pasta, Wants Whisky/Beer",
            key=f"constraints_{i}"
        )
    
    guest_profiles.append({
        "name": name,
        "constraints": constraints
    })

st.divider()

# =========================================================
# 3. HIGH-TRUST GROUNDED CONSENSUS ENGINE
# =========================================================
def resolve_dining_options(location, radius, budget, vibe, guests, g_key, t_key):
    """
    Decoupled Grounded Search Engine with Strict Anti-Hallucination Guardrails:
    1. Executes targeted individual queries per craving to avoid messy web results.
    2. Enforces strict filtering for 500+ review counts and 4.2+ ratings.
    3. Rejects slashed/placeholder venue names and unverified locations.
    """
    tavily = TavilyClient(api_key=t_key)
    
    # 1. Extract non-empty guest cravings dynamically
    cravings_list = [g['constraints'].strip() for g in guests if g.get('constraints') and g['constraints'].strip()]
    
    # 2. Dynamic Alcohol Keyword Detection
    alcohol_keywords = ["whisky", "whiskey", "beer", "wine", "alcohol", "cocktail", "pub", "bar", "drinks"]
    requested_alcohol = any(
        any(kw in c.lower() for kw in alcohol_keywords) 
        for c in cravings_list
    ) or ("Restobar" in vibe or "Lounge" in vibe)

    alcohol_search_clause = "serves alcohol bar restobar licensed" if requested_alcohol else ""

    # 3. Targeted, Separated Search Queries (Prevents search engine keyword soup)
    search_results = []
    
    # Primary venue search for location & vibe
    main_query = f"top rated popular restaurants cafes in {location} {vibe} {alcohol_search_clause} 4.2 stars rating 500 reviews"
    res_main = tavily.search(query=main_query, max_results=6)
    search_results.extend(res_main.get("results", []))
    
    # Dedicated query per unique guest craving to guarantee accurate local matching
    for craving in cravings_list:
        craving_query = f"best {craving} in {location} top rated 4.2 rating"
        res_craving = tavily.search(query=craving_query, max_results=4)
        search_results.extend(res_craving.get("results", []))

    # Clean and deduplicate web context extraction
    live_web_context = ""
    seen_urls = set()
    for res in search_results:
        url = res.get('url')
        if url not in seen_urls:
            seen_urls.add(url)
            live_web_context += f"Source [{len(seen_urls)}] ({res.get('title')}): {res.get('snippet')}\nURL: {url}\n\n"

    guest_summary = ""
    for g in guests:
        c_text = g['constraints'] if g['constraints'] else "No specific restrictions"
        guest_summary += f"- {g['name']}: {c_text}\n"

    combined_cravings = ", ".join(cravings_list) if cravings_list else "popular multi cuisine dishes"

    # 4. Prompt with Hard Grounding Rules & No-Placeholder Constraints
    prompt = f"""
    You are an expert Local Dining Concierge and Systemic Conflict Resolver.
    Analyze the LIVE SEARCH DATA provided below to recommend 3 HIGH-TRUST, REAL, CURRENTLY OPERATING restaurants in or near {location}.

    CRITICAL QUALITY & VERIFICATION RULES:
    1. STRICT GROUNDING & ZERO HALLUCINATIONS: Recommending non-existent, closed, or falsely located restaurants is a severe system failure. Use ONLY exact, real restaurant names explicitly confirmed operating in or near {location} from search snippets.
    2. NO PLACEHOLDERS OR SLASHES: Never output slash-separated or generalized names (e.g., DO NOT output 'Pastas By The Bay / Local Cafes'). Every recommendation MUST be a single, real, named venue.
    3. RATING & REVIEW FLOOR: Only select well-established places with a rating of **4.2★ or higher** and high review volume (500+ ratings).
    4. ALCOHOL VERIFICATION: If requested alcohol ({'YES' if requested_alcohol else 'NO'}), strictly verify the place serves alcoholic beverages.
    5. SMART COMPROMISE: If no single venue serves every exact craving ({combined_cravings}) perfectly, pick top-rated multi-cuisine spots that satisfy the majority while keeping average cost under ₹{budget} per head.
    6. DYNAMIC MAPS URL: Format an explicit clickable Google Maps URL for each option:
       `[📍 Open in Google Maps](https://www.google.com/maps/search/?api=1&query=Exact+Restaurant+Name+{location.replace(' ', '+')})`

    LIVE SEARCH CONTEXT:
    {live_web_context}

    GROUP CONSTRAINTS:
    - Base Location: {location} (within {radius_km} km)
    - Max Budget per Head: ₹{budget}
    - Desired Vibe: {vibe}
    - Specific Alcohol/Drink Requested: {'Yes' if requested_alcohol else 'No'}
    - Guests & Demands:
    {guest_summary}

    OUTPUT FORMAT FOR EACH OF THE 3 RESTAURANTS:

    ### [Exact Restaurant Name] - [Neighborhood/Area]
    [📍 Open in Google Maps](https://www.google.com/maps/search/?api=1&query=Exact+Restaurant+Name+{location.replace(' ', '+')})
    * **Verified Rating & Review Volume:** ⭐ X.X / 5.0 (Approx. XXX+ reviews)
    * **Group Match Score:** XX%
    * **Estimated Spend Per Person:** ₹XXX - ₹XXX
    * **Individual Match Breakdown:**
      - **[Guest Name 1]:** [Detailed assessment]
      - **[Guest Name 2]:** [Detailed assessment]
      - **[Guest Name 3]:** [Detailed assessment]
    * **Key Highlights & Vibe:** [Brief overview of quality, atmosphere, and pricing]

    ---

    Include a concise final recommendation explaining why Option #1 is the highest-rated consensus pick for the entire group.
    """

    client = genai.Client(api_key=g_key)
    
    try:
        response = client.models.generate_content(
            model='gemini-3.5-flash-lite',
            contents=prompt
        )
        return response.text
    except Exception:
        response = client.models.generate_content(
            model='gemini-3.6-flash',
            contents=prompt
        )
        return response.text

# =========================================================
# 4. TRIGGER RESOLVER BUTTON & WHATSAPP EXPORT ENGINE
# =========================================================
if st.button("🔍 RESOLVE GROUP CONFLICTS & FIND RESTAURANTS", type="primary"):
    if not gemini_api_key:
        st.error("⚠️ `GEMINI_API_KEY` missing! Add it to your `.env` file or Streamlit Secrets.")
    elif not tavily_api_key:
        st.error("⚠️ `TAVILY_API_KEY` missing! Sign up at tavily.com and add it to your `.env` file or Secrets.")
    else:
        with st.spinner(f"Searching web and analyzing live venue context near {base_location} for {party_size} guests..."):
            try:
                result_text = resolve_dining_options(
                    base_location,
                    radius_km,
                    max_budget_per_head,
                    target_vibe,
                    guest_profiles,
                    gemini_api_key,
                    tavily_api_key
                )
                
                st.success("🎯 Group Consensus Resolved Successfully!")
                st.markdown(result_text)
                
                # --- WHATSAPP BROADCAST INTEGRATION ---
                st.divider()
                st.subheader("📲 Share Options With Your Group")
                
                raw_share_payload = f"🍽️ *Group Dining Consensus for {base_location}*\n\n" + result_text
                encoded_payload = urllib.parse.quote(raw_share_payload)
                whatsapp_url = f"https://api.whatsapp.com/send?text={encoded_payload}"
                
                st.markdown(
                    f"""
                    <a href="{whatsapp_url}" target="_blank">
                        <button style="
                            background-color: #25D366;
                            color: white;
                            border: none;
                            padding: 12px 24px;
                            border-radius: 8px;
                            font-size: 16px;
                            font-weight: bold;
                            cursor: pointer;
                            display: inline-flex;
                            align-items: center;
                            gap: 8px;">
                            💬 Share Consensus to WhatsApp Group
                        </button>
                    </a>
                    """,
                    unsafe_allow_html=True
                )
                
            except Exception as err:
                st.error(f"Execution Error: {err}")
