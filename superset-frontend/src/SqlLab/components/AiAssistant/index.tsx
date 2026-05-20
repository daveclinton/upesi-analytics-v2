/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements.  See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership.  The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License.  You may obtain a copy of the License at
 *
 *   http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied.  See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
import { useCallback } from 'react';
import { useDispatch } from 'react-redux';
import { t } from '@apache-superset/core/translation';
import { css, styled } from '@apache-superset/core/theme';
import { queryEditorSetSql } from 'src/SqlLab/actions/sqlLab';
import ChatPanel from './ChatPanel';
import useSqlLabContext from './hooks/useSqlLabContext';

const Panel = styled.aside`
  ${({ theme }) => css`
    display: flex;
    width: 100%;
    height: 100%;
    min-height: 0;
    box-sizing: border-box;
    flex-direction: column;
    border-left: 1px solid ${theme.colorBorderSecondary};
    background: ${theme.colorBgBase};
  `}
`;

const Header = styled.div`
  ${({ theme }) => css`
    padding: ${theme.sizeUnit * 3}px;
    border-bottom: 1px solid ${theme.colorBorderSecondary};
    color: ${theme.colorText};
    font-size: ${theme.fontSizeLG}px;
    font-weight: ${theme.fontWeightStrong};
  `}
`;

export default function AiAssistant() {
  const dispatch = useDispatch();
  const context = useSqlLabContext();

  const insertSql = useCallback(
    (sql: string) => {
      if (context.queryEditor) {
        dispatch(queryEditorSetSql(context.queryEditor, sql));
      }
    },
    [context.queryEditor, dispatch],
  );

  const copySql = useCallback((sql: string) => {
    navigator.clipboard?.writeText(sql);
  }, []);

  return (
    <Panel data-test="sqllab-ai-assistant">
      <Header>{t('Upesi AI')}</Header>
      <ChatPanel
        context={context}
        onCopySql={copySql}
        onInsertSql={insertSql}
      />
    </Panel>
  );
}
