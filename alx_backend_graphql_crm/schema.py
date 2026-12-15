import graphene
from crm.schema import Mutation, Query

schema = graphene.Schema(query=Query, mutation=Mutation)
