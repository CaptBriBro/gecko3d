# Run after create_instances.py; classes are retained after saving/reopening.
SupportoPCB = cad.template('SupportoPCB')
a = cad.instance('A')
a.update(height=4)
c = SupportoPCB(name='C', length=30, location=(0, 40, 0))
print(c.parameters)
# Cross-project transfer:
# Save cad.template_definition('SupportoPCB') as JSON, or export it via the GUI.
# In a different project: SupportoPCB = cad.import_template(definition_dict)
