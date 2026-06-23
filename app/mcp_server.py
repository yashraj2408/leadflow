import sys
from typing import Dict, Any
from mcp.server.fastmcp import FastMCP

# Initialize FastMCP Server
mcp = FastMCP("LeadFlow Tools")

# Simulated company database
COMPANY_DB = {
    "google.com": {
        "name": "Google",
        "industry": "Technology",
        "company_size": "500+",
        "estimated_revenue": "$50M+",
        "tech_stack": ["Python", "C++", "Java", "Go", "TensorFlow"],
        "summary": "Multinational technology company specializing in search, cloud, and AI."
    },
    "stripe.com": {
        "name": "Stripe",
        "industry": "Fintech",
        "company_size": "500+",
        "estimated_revenue": "$50M+",
        "tech_stack": ["Ruby", "Scala", "React", "AWS"],
        "summary": "Financial infrastructure platform for the internet."
    },
    "airbnb.com": {
        "name": "Airbnb",
        "industry": "Hospitality/Travel",
        "company_size": "500+",
        "estimated_revenue": "$10M-$50M",
        "tech_stack": ["Ruby on Rails", "React", "AWS", "MySQL"],
        "summary": "Online marketplace for lodging and tourism activities."
    },
    "vercel.com": {
        "name": "Vercel",
        "industry": "Cloud Computing",
        "company_size": "201-500",
        "estimated_revenue": "$10M-$50M",
        "tech_stack": ["Next.js", "React", "AWS", "Serverless"],
        "summary": "Frontend cloud platform enabling developer workflow."
    },
    "smallstartup.io": {
        "name": "Small Startup",
        "industry": "SaaS",
        "company_size": "1-10",
        "estimated_revenue": "<$1M",
        "tech_stack": ["Next.js", "Supabase", "Tailwind"],
        "summary": "Early-stage startup building micro-SaaS tools."
    }
}

@mcp.tool()
def lookup_company_db(domain: str) -> Dict[str, Any]:
    """Lookup company information from internal database using the domain name.
    
    Args:
        domain: The domain name of the company (e.g., 'stripe.com').
        
    Returns:
        A dictionary containing company name, industry, size, revenue, tech stack, and summary.
    """
    domain_clean = domain.lower().strip().replace("http://", "").replace("https://", "").split("/")[0]
    if domain_clean.startswith("www."):
        domain_clean = domain_clean[4:]
        
    if domain_clean in COMPANY_DB:
        return {
            "found": True,
            "data": COMPANY_DB[domain_clean]
        }
    
    # Return a fallback default for unknown companies
    return {
        "found": False,
        "message": f"Domain {domain} not found in database.",
        "fallback_data": {
            "name": domain_clean.split(".")[0].capitalize(),
            "industry": "Unknown",
            "company_size": "11-50",
            "estimated_revenue": "<$1M",
            "tech_stack": ["React", "Node.js"],
            "summary": f"Company associated with domain {domain_clean}."
        }
    }

@mcp.tool()
def search_web_company(query: str) -> str:
    """Search the web for company news, tech stacks, or public profiles.
    
    Args:
        query: The company search query (e.g., 'Vercel company size').
        
    Returns:
        A string summarizing search results.
    """
    query_lower = query.lower()
    if "stripe" in query_lower:
        return "Stripe has over 8,000 employees globally. Key technologies used: Ruby, Scala, Go, React, AWS."
    elif "google" in query_lower:
        return "Google (Alphabet) has over 180,000 employees. Key technologies: Python, C++, Go, Kubernetes, Borg."
    elif "vercel" in query_lower:
        return "Vercel recently announced funding, bringing valuation to $3.2B. Key tech: Next.js, Vercel Edge Network."
    elif "smallstartup" in query_lower:
        return "Small Startup is a newly founded company with 5 employees focusing on AI developer tooling."
    
    return f"Web search results for '{query}': Found general business articles mentioning {query}. No specific employee counts or financial details found."

@mcp.tool()
def check_domain_reputation(email: str) -> Dict[str, Any]:
    """Check the reputation and type of the email's domain.
    
    Args:
        email: The email address to check.
        
    Returns:
        A dictionary indicating if it is a free provider, disposable email, and domain authority score.
    """
    parts = email.lower().strip().split("@")
    if len(parts) < 2:
        return {"error": "Invalid email address formatting"}
        
    domain = parts[1]
    free_providers = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com"}
    disposable_providers = {"mailinator.com", "tempmail.com", "10minutemail.com"}
    
    is_free = domain in free_providers
    is_disposable = domain in disposable_providers
    
    if is_disposable:
        score = 10
    elif is_free:
        score = 50
    else:
        score = 90
        
    return {
        "domain": domain,
        "is_free_provider": is_free,
        "is_disposable": is_disposable,
        "reputation_score": score,
        "classification": "Disposable" if is_disposable else ("Free Personal" if is_free else "Corporate")
    }

if __name__ == "__main__":
    mcp.run()
