{#- The page's three bands, judged on the rounded percent that people see (see src/delay_radar/site_data.py). -#}
{% macro risk_level(pct) -%}
case
  when {{ pct }} >= {{ var('high_from_pct') }} then 'High'
  when {{ pct }} >= {{ var('low_below_pct') }} then 'Moderate'
  else 'Low'
end
{%- endmacro %}
