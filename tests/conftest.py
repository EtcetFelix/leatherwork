from hypothesis import settings

# Render time depends on machine load, and timing is not a property under test.
settings.register_profile("leatherwork", deadline=None)
settings.load_profile("leatherwork")
