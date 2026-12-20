from alembic import context
from app.db import Base,engine
from app import models,device_telemetry,delivery,admin_models,scheduling,integration_access_v2,integration_sensors_v2,integration_models_v2
config=context.config
target_metadata=Base.metadata
if context.is_offline_mode():
    context.configure(url=str(engine.url),target_metadata=target_metadata,literal_binds=True)
    with context.begin_transaction():context.run_migrations()
else:
    with engine.connect() as connection:
        sqlite=connection.dialect.name=='sqlite'
        # SQLite's documented batch table-rebuild workflow. Applies only to this
        # schema-migration connection; application connections always enforce FKs.
        if sqlite:
            connection.exec_driver_sql('PRAGMA foreign_keys=OFF');connection.commit()
        try:
            context.configure(connection=connection,target_metadata=target_metadata,render_as_batch=True)
            with context.begin_transaction():
                context.run_migrations()
                if sqlite and connection.exec_driver_sql('PRAGMA foreign_key_check').fetchall():
                    raise RuntimeError('Migration failed relational integrity validation')
            connection.commit()
        except Exception:
            connection.rollback();raise
        finally:
            if sqlite:
                connection.exec_driver_sql('PRAGMA foreign_keys=ON');connection.commit()
