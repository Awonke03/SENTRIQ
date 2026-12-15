import torch
from torch import nn
from torch_geometric.nn import SAGEConv, GATv2Conv, GCNConv

class GraphEdgeClassifier(nn.Module):
    """Score edges using a graph containing strictly earlier transactions."""
    def __init__(self, node_dim, edge_dim, hidden=64, kind='sage', dropout=.2):
        super().__init__()
        conv={'sage':SAGEConv,'gat':GATv2Conv,'gcn':GCNConv}[kind]
        self.first=conv(node_dim,hidden)
        self.second=conv(hidden,hidden)
        self.head=nn.Sequential(nn.Linear(hidden*2+edge_dim,hidden),nn.ReLU(),nn.Dropout(dropout),nn.Linear(hidden,1))
        self.drop=nn.Dropout(dropout)
    def forward(self,x,history,query,edge_features):
        h=self.second(self.drop(self.first(x,history).relu()),history).relu()
        return self.head(torch.cat([h[query[0]],h[query[1]],edge_features],dim=-1)).squeeze(-1)

class SequenceClassifier(nn.Module):
    def __init__(self, dim, hidden=64, heads=4, layers=2, max_len=64):
        super().__init__()
        self.embed=nn.Linear(dim,hidden)
        self.position=nn.Parameter(torch.zeros(1,max_len,hidden))
        self.encoder=nn.TransformerEncoder(nn.TransformerEncoderLayer(hidden,heads,hidden*4,batch_first=True),layers)
        self.head=nn.Linear(hidden,1)
    def forward(self,x,padding):
        h=self.embed(x)+self.position[:,:x.shape[1]]
        h=self.encoder(h,src_key_padding_mask=padding)
        return self.head(h[:,-1]).squeeze(-1)

class Autoencoder(nn.Module):
    def __init__(self,dim):
        super().__init__()
        self.net=nn.Sequential(nn.Linear(dim,64),nn.ReLU(),nn.Linear(64,8),nn.ReLU(),nn.Linear(8,64),nn.ReLU(),nn.Linear(64,dim))
    def forward(self,x): return self.net(x)
