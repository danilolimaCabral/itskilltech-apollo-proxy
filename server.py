import os
import json
import requests
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

APOLLO_API_KEY = os.environ.get('APOLLO_API_KEY', 'kpq_JDTjc3H_iEch8oFoPw')
APOLLO_BASE_URL = 'https://api.apollo.io/api/v1'

INDUSTRY_MAP = {
    'tecnologia': 'computer software',
    'ti': 'information technology and services',
    'software': 'computer software',
    'saas': 'computer software',
    'financeiro': 'financial services',
    'saude': 'hospital & health care',
    'educacao': 'e-learning',
    'varejo': 'retail',
    'logistica': 'logistics and supply chain',
    'marketing': 'marketing and advertising',
    'rh': 'staffing and recruiting',
    'consultoria': 'management consulting',
    'industria': 'industrial automation',
    'construcao': 'construction',
    'alimentacao': 'food & beverages',
}

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'service': 'Apollo.io Proxy'})

@app.route('/search', methods=['POST'])
def search():
    try:
        data = request.get_json() or {}
        
        country = data.get('country', 'Brazil')
        industry_raw = data.get('industry', '').lower()
        num_results = min(int(data.get('num_results', 25)), 100)
        employee_ranges = data.get('employee_ranges', ['1,10', '11,50', '51,200'])
        
        # Mapear setor para inglês se necessário
        industry = INDUSTRY_MAP.get(industry_raw, industry_raw) if industry_raw else 'information technology and services'
        
        # Calcular páginas necessárias (Apollo retorna max 25 por página)
        per_page = 25
        pages_needed = (num_results + per_page - 1) // per_page
        
        all_orgs = []
        
        for page in range(1, pages_needed + 1):
            payload = {
                "page": page,
                "per_page": per_page,
                "organization_locations": [country],
                "organization_industry_tag_ids": [],
                "organization_num_employees_ranges": employee_ranges,
                "q_organization_keyword_tags": [industry] if industry else [],
            }
            
            headers = {
                'Content-Type': 'application/json',
                'Cache-Control': 'no-cache',
                'X-Api-Key': APOLLO_API_KEY
            }
            
            resp = requests.post(
                f'{APOLLO_BASE_URL}/mixed_companies/search',
                json=payload,
                headers=headers,
                timeout=30
            )
            
            if resp.status_code != 200:
                # Tentar endpoint alternativo de organizações
                resp = requests.post(
                    f'{APOLLO_BASE_URL}/organizations/search',
                    json=payload,
                    headers=headers,
                    timeout=30
                )
            
            if resp.status_code == 200:
                result = resp.json()
                orgs = result.get('organizations', result.get('accounts', []))
                all_orgs.extend(orgs)
                
                # Verificar se há mais páginas
                total = result.get('pagination', {}).get('total_entries', 0)
                if len(all_orgs) >= total or len(all_orgs) >= num_results:
                    break
            else:
                break
        
        # Limitar ao número solicitado
        all_orgs = all_orgs[:num_results]
        
        # Formatar resultados
        leads = []
        for org in all_orgs:
            name = org.get('name', '')
            if not name:
                continue
                
            domain = org.get('primary_domain', org.get('website_url', ''))
            if domain and not domain.startswith('http'):
                domain = f'https://{domain}'
            
            city = org.get('city', '')
            country_name = org.get('country', '')
            location = f"{city}, {country_name}".strip(', ')
            
            employees = org.get('estimated_num_employees', 0)
            if employees:
                if employees < 11:
                    emp_range = '1-10'
                elif employees < 51:
                    emp_range = '11-50'
                elif employees < 201:
                    emp_range = '51-200'
                elif employees < 501:
                    emp_range = '201-500'
                else:
                    emp_range = '500+'
            else:
                emp_range = org.get('num_employees_range', 'N/A')
            
            revenue = org.get('annual_revenue_printed', org.get('annual_revenue', ''))
            
            leads.append({
                'id': org.get('id', ''),
                'name': name,
                'company': name,
                'email': f"contato@{org.get('primary_domain', 'empresa.com')}",
                'phone': org.get('phone', ''),
                'website': domain,
                'location': location,
                'city': city,
                'country': country_name,
                'industry': org.get('industry', industry),
                'employees': emp_range,
                'revenue': str(revenue) if revenue else '',
                'logo': org.get('logo_url', ''),
                'description': org.get('short_description', ''),
                'linkedin': org.get('linkedin_url', ''),
                'source': 'Apollo.io'
            })
        
        return jsonify({
            'success': True,
            'total': len(leads),
            'leads': leads
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'leads': []
        }), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 3001))
    app.run(host='0.0.0.0', port=port, debug=False)
