local bundle = import 'bundle_services.jsonnet';
local envs = import 'services_envs.jsonnet';
local secretEnvs = std.extVar('secret_envs');
local ServiceSpec = bundle.ServiceSpec;

{
  name: 'wordybot',
  networks: {
    default: {
      ipam: {
        config: [
          { subnet: '172.30.45.0/24' },
        ],
      },
    },
  },
  services: {
    'event-queue': bundle.bundleService(ServiceSpec {
      name: 'event-queue',
      env: envs.event_queue,
    }),

    'deck-manager': bundle.bundleService(ServiceSpec {
      name: 'deck-manager',
      env: envs.deck_manager,
      secret_env: secretEnvs['deck-manager'],
      ports: bundle.samePortMapping(8081),
      depends_on: bundle.dependsOnServiceStarted('event-queue'),
    }),

    'tts-worker': bundle.bundleService(ServiceSpec {
      name: 'tts-worker',
      env: envs.tts_worker,
      secret_env: secretEnvs['tts-worker'],
      depends_on: bundle.dependsOnServiceStarted('event-queue'),
    }),

    'tashkeel-service': bundle.bundleService(ServiceSpec {
      name: 'tashkeel-service',
      env: envs.tashkeel_service,
      secret_env: secretEnvs['tashkeel-service'],
    }),

    'roles-managemnet': bundle.bundleService(ServiceSpec {
      name: 'roles-managemnet',
      env: envs.roles_management,
      secret_env: secretEnvs['roles-managemnet'],
      ports: bundle.samePortMapping(8082),
    }),

    'api-gateway': bundle.bundleService(ServiceSpec {
      name: 'api-gateway',
      env: envs.api_gateway,
      secret_env: secretEnvs['api-gateway'],
      ports: bundle.samePortMapping(8080),
      depends_on:
        bundle.dependsOnServiceStarted('deck-manager') +
        bundle.dependsOnServiceStarted('roles-managemnet') +
        bundle.dependsOnServiceStarted('tashkeel-service'),
    }),

    frontend: bundle.bundleService(ServiceSpec {
      name: 'frontend',
      env: envs.frontend,
      base_image: 'registry.gitlab.com/kirilldarealcaucasian/wordy',
      extra_hosts: null,
      ports: bundle.samePortMapping(3000),
      depends_on: bundle.dependsOnServiceStarted('api-gateway'),
    }),
  },
}

