{
  local base_image = 'registry.gitlab.com/kirilldarealcaucasian/wordy',
  local image_tag = '${IMAGE_TAG}',
  local pull_policy = 'always',
  local restart = 'unless-stopped',
  local host_gateway = ['host.docker.internal:host-gateway'],
  
  ServiceSpec:: {
    name: error 'ServiceSpec.name must be specified',
    base_image: base_image,
    env: {},
    secret_env: {},
    ports: null,
    depends_on: null,
    extra_hosts: host_gateway,
  },

  dependsOnServiceStarted(service_name):: {
    [service_name]: {
      condition: 'service_started',
    },
  },

  samePortMapping(port):: [
    '127.0.0.1:%s:%s' % [port, port],
  ],

  imageRef(base_image, service_name)::
    '%s/%s:%s' % [base_image, service_name, image_tag],

  bundleService(spec)::
    local service = self.ServiceSpec + spec;
    local image = self.imageRef(service.base_image, service.name);
    {
      image: image,
      container_name: 'wordy-' + service.name,
      pull_policy: pull_policy,
      restart: restart,
      environment: service.secret_env + service.env,
      [if service.extra_hosts != null then 'extra_hosts' else null]: service.extra_hosts,
      [if service.ports != null then 'ports' else null]: service.ports,
      [if service.depends_on != null then 'depends_on' else null]: service.depends_on,
    },
}

