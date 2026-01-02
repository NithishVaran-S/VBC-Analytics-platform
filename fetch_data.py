import pymssql
import pandas as pd
import json


def generate_aco_json():
    # Database connection details
    server = "flight-sql-server-123.database.windows.net"
    user = "sqladmin@flight-sql-server-123"
    password = "Yuvan2004."
    database = "flightdb"

    # Connect to Azure SQL
    conn = pymssql.connect(server=server, user=user, password=password, database=database)

    # Get the most recent Performance_Year
    with conn.cursor() as cursor:
        cursor.execute("SELECT MAX(Performance_Year) FROM ACO_Performance;")
        latest_year = cursor.fetchone()[0]

    # Load only that year's data
    query = f"""
    SELECT 
        ACO_ID, ACO_Name, QualScore, N_AB, ABtotExp, ABtotBnchmk, EarnSaveLoss,
        Per_Capita_Exp_TOTAL_PY, UpdatedBnchmk, FinalShareRate, Performance_Year, Risk_Model,
        N_AB_Year_ESRD_PY, N_AB_Year_DIS_PY, N_AB_Year_AGED_Dual_PY, N_AB_Year_AGED_NonDual_PY,
        Per_Capita_Exp_ALL_ESRD_PY, Per_Capita_Exp_ALL_DIS_PY, Per_Capita_Exp_ALL_AGDU_PY, Per_Capita_Exp_ALL_AGND_PY,
        N_PCP, N_Spec, N_NP, N_PA, N_CNS, N_CAH, N_FQHC, N_RHC, N_ETA, N_Hosp, N_Fac_Other
    FROM ACO_Performance
    WHERE Performance_Year = {latest_year};
    """

    df = pd.read_sql(query, conn)
    conn.close()

    # Function to clean numeric values
    def clean_number(val):
        if pd.isna(val):
            return None
        if isinstance(val, str):
            val = val.replace(",", "").replace("$", "").replace("%", "")
        try:
            return float(val)
        except (ValueError, TypeError):
            return None

    # Apply cleaning
    for col in df.columns:
        if col not in ["ACO_ID", "ACO_Name", "Risk_Model"]:
            df[col] = df[col].apply(clean_number)

    # Build JSON data
    json_data = []
    for _, row in df.iterrows():

        penalties = []

        # Case 1: Two-sided model with losses
        if row["EarnSaveLoss"] is not None and row["EarnSaveLoss"] < 0:
            loss_amount = abs(row["EarnSaveLoss"])
            shared_loss_rate = 0.50  # assumed fixed
            shared_loss_payment = loss_amount * shared_loss_rate

            if row["Risk_Model"] == "Two-Sided":
                penalties.append({
                    "type": "Shared Loss Payment",
                    "amount": shared_loss_payment,
                    "status": "active",
                    "description": f"ACO incurred a ${loss_amount:,.0f} loss. "
                                   f"At 50% shared loss rate, repayment = ${shared_loss_payment:,.0f}."
                })

                # Additional penalty if quality < 30
                if row["QualScore"] is not None and row["QualScore"] < 30:
                    penalties.append({
                        "type": "Quality Impact",
                        "amount": shared_loss_payment,
                        "status": "active",
                        "description": "Quality score below 30%. CMS applies the maximum "
                                       "shared loss rate, removing any favorable adjustment."
                    })

        # Case 2: One-sided model with poor quality
        elif row["Risk_Model"] == "One-Sided" and row["QualScore"] is not None and row["QualScore"] < 30:
            penalties.append({
                "type": "Forfeited Shared Savings",
                "amount": 0,
                "status": "active",
                "description": "In a one-sided model, poor quality (<30%) forfeits eligibility "
                               "for shared savings payments."
            })

        json_data.append({
            "id": row["ACO_ID"],
            "name": row["ACO_Name"],
            "qualityScore": row["QualScore"],
            "beneficiaries": int(row["N_AB"]) if not pd.isna(row["N_AB"]) else None,
            "totalSpending": row["ABtotExp"],
            "benchmarkSpending": row["ABtotBnchmk"],
            "sharedSavings": row["EarnSaveLoss"],
            "perBeneficiaryExpenditure": row["Per_Capita_Exp_TOTAL_PY"],
            "cmsTarget": row["UpdatedBnchmk"],
            "modelType": row["Risk_Model"],
            "beneficiaryCounts": {
                "esrd": int(row["N_AB_Year_ESRD_PY"]) if not pd.isna(row["N_AB_Year_ESRD_PY"]) else None,
                "disabled": int(row["N_AB_Year_DIS_PY"]) if not pd.isna(row["N_AB_Year_DIS_PY"]) else None,
                "agedDual": int(row["N_AB_Year_AGED_Dual_PY"]) if not pd.isna(row["N_AB_Year_AGED_Dual_PY"]) else None,
                "agedNonDual": int(row["N_AB_Year_AGED_NonDual_PY"]) if not pd.isna(row["N_AB_Year_AGED_NonDual_PY"]) else None
            },
            "perCapitaExpenditureBreakdown": {
                "esrd": row["Per_Capita_Exp_ALL_ESRD_PY"],
                "disabled": row["Per_Capita_Exp_ALL_DIS_PY"],
                "agedDual": row["Per_Capita_Exp_ALL_AGDU_PY"],
                "agedNonDual": row["Per_Capita_Exp_ALL_AGND_PY"]
            },
            "providerCounts": {
                "Primary Care Physicians": int(row["N_PCP"]) if not pd.isna(row["N_PCP"]) else None,
                "Specialists": int(row["N_Spec"]) if not pd.isna(row["N_Spec"]) else None,
                "Nurse Practitioners": int(row["N_NP"]) if not pd.isna(row["N_NP"]) else None,
                "Physician Assistants": int(row["N_PA"]) if not pd.isna(row["N_PA"]) else None,
                "Clinical Nurse Specialists": int(row["N_CNS"]) if not pd.isna(row["N_CNS"]) else None,
                "Critical Access Hospitals": int(row["N_CAH"]) if not pd.isna(row["N_CAH"]) else None,
                "Federally Qualified Health Centers": int(row["N_FQHC"]) if not pd.isna(row["N_FQHC"]) else None,
                "Rural Health Clinics": int(row["N_RHC"]) if not pd.isna(row["N_RHC"]) else None,
                "Electing Teaching Amendment Hospitals": int(row["N_ETA"]) if not pd.isna(row["N_ETA"]) else None,
                "Hospitals": int(row["N_Hosp"]) if not pd.isna(row["N_Hosp"]) else None,
                "Other Facilities": int(row["N_Fac_Other"]) if not pd.isna(row["N_Fac_Other"]) else None,
            },
            "penalties": penalties
        })

    # Save to JSON file
    output_path = "data/aco_data_full_provider_names.json"
    with open(output_path, "w") as f:
        json.dump(json_data, f, indent=2)

    print(f"JSON saved to {output_path} with data from Performance Year {latest_year}")
    return {"status": "success", "file": output_path, "year": latest_year}
